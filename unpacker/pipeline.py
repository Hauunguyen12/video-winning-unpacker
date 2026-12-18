"""End-to-end v2.3 orchestrator for Video Winning Unpacker (Full Ceiling Edition)."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .config import PROFILES, UnpackProfile
from .frames import extract_hybrid_frames
from .framing import analyze_shots_framing
from .motion import analyze_shots_motion
from .ocr import extract_on_screen_text
from .packager import (
    build_contact_sheet,
    compute_file_sha256,
    generate_pack_markdown,
    is_cached,
    write_meta_json,
)
from .shots import segment_shots
from .telemetry import classify_shot_energy, probe_video, update_first_word_from_asr
from .transcription import slice_words_for_shot, transcribe_video


@dataclass
class UnpackOutcome:
    video_path: Path
    output_dir: Path
    cached: bool
    elapsed_sec: float
    pack_md_path: Path
    meta_json_path: Path
    contact_sheets: List[Path]
    keyframes_dir: Path
    shots_count: int
    video_type: str
    hook_tag: str
    avg_wps: float
    visual_hook_ocr: str = ""


def unpack_video(
    video_path: Path,
    output_root: Path = Path("unpacked"),
    mode: str = "balanced",
    threshold: Optional[float] = None,
    force: bool = False,
    groq_api_key: Optional[str] = None,
    skip_asr: bool = False,
    skip_ocr: bool = False,
) -> UnpackOutcome:
    """Run the full Video Winning Unpacker v2.3 pipeline on a single video file."""
    t0 = time.perf_counter()
    video_path = Path(video_path).resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy video: {video_path}")

    profile: UnpackProfile = PROFILES.get(mode, PROFILES["balanced"])
    scene_threshold = threshold if threshold is not None else profile.scene_threshold

    slug = video_path.stem
    out_dir = Path(output_root).resolve() / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    keyframes_dir = out_dir / "keyframes_start"

    sha256_hex = compute_file_sha256(video_path)
    if not force and is_cached(out_dir, sha256_hex, profile.name):
        meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
        sheets = [out_dir / name for name in meta.get("assets", {}).get("contact_sheets", [])]
        return UnpackOutcome(
            video_path=video_path,
            output_dir=out_dir,
            cached=True,
            elapsed_sec=round(time.perf_counter() - t0, 2),
            pack_md_path=out_dir / "pack_for_ai.md",
            meta_json_path=out_dir / "meta.json",
            contact_sheets=sheets,
            keyframes_dir=keyframes_dir,
            shots_count=meta.get("shots_summary", {}).get("total_shots", 0),
            video_type=meta.get("telemetry", {}).get("video_type", ""),
            hook_tag=meta.get("transcript", {}).get("hook_tag", ""),
            avg_wps=meta.get("transcript", {}).get("avg_wps", 0.0),
            visual_hook_ocr=meta.get("visual_hook_ocr", ""),
        )

    # Layer 1 — Telemetry, Silence Pockets & Audio Energy / SFX Spikes
    telemetry, loudness_envelope = probe_video(video_path)

    # Layer 2 — Word-Level Transcription & Pacing
    transcript = transcribe_video(
        video_path=video_path,
        duration_sec=telemetry.duration,
        has_audio=telemetry.has_audio,
        api_key=groq_api_key,
        skip_asr=skip_asr,
    )
    update_first_word_from_asr(telemetry, transcript.first_word_start)

    # Layer 3 — Adaptive Shot Segmentation
    shots, asl, detector_used = segment_shots(
        video_path=video_path,
        duration=telemetry.duration,
        threshold=scene_threshold,
    )

    # Map words (end-weighted alignment) + audio energy + SFX spikes -> shots
    total_shots = len(shots)
    for idx, shot in enumerate(shots):
        dialogue, w_count, wps = slice_words_for_shot(
            transcript.words,
            shot.start,
            shot.end,
            is_last=(idx == total_shots - 1),
        )
        shot.dialogue = dialogue
        shot.words_count = w_count
        shot.wps = wps
        shot.audio_energy = classify_shot_energy(loudness_envelope, shot.start, shot.end)
        shot.sfx_spikes = [
            sp.timestamp for sp in telemetry.sfx_spikes if shot.start <= sp.timestamp < shot.end
        ]

    # Layer 4 — Hybrid Smart Frame Extraction + Hard Shot-Boundary Sharpness Picker
    hook_frames, body_frames, shot_flow_samples = extract_hybrid_frames(
        video_path=video_path,
        duration=telemetry.duration,
        shots=shots,
        profile=profile,
        keyframes_dir=keyframes_dir,
    )

    # Layer 5 — Optical Flow Camera Motion Classifier
    analyze_shots_motion(
        shots=shots,
        shot_flow_samples=shot_flow_samples,
        enabled=profile.extract_optical_flow,
    )

    # Shot Scale, Subject / Hand-Prop & Lighting DNA
    analyze_shots_framing(shots=shots, body_frames=body_frames)

    # On-Screen Text & Visual Hook OCR (Caption-Focused Filter)
    visual_hook_ocr, shot_ocr_map, ocr_warning = extract_on_screen_text(
        hook_frames=hook_frames,
        body_frames=body_frames,
        enabled=not skip_ocr,
    )
    for shot in shots:
        shot.on_screen_text = shot_ocr_map.get(shot.shot_id, "")

    # Layer 6 — Packager
    shot_motion_map = {s.shot_id: s.camera_motion for s in shots}
    contact_sheet_paths: List[Path] = []

    if hook_frames:
        hook_sheet_path = out_dir / "contact_sheet_hook.jpg"
        built = build_contact_sheet(
            frames=hook_frames,
            output_path=hook_sheet_path,
            tile_width=profile.hook_tile_width,
            cols=min(5, max(1, len(hook_frames))),
            banner_title=f"HOOK ZONE (0:00–0:05) — {telemetry.filename} — {transcript.hook_tag}",
        )
        if built:
            contact_sheet_paths.append(built)

    if body_frames:
        max_per_sheet = profile.body_max_tiles_per_sheet
        total_sheets = math.ceil(len(body_frames) / max_per_sheet)
        for s_idx in range(total_sheets):
            chunk = body_frames[s_idx * max_per_sheet : (s_idx + 1) * max_per_sheet]
            sheet_name = f"contact_sheet_body_{s_idx + 1:02d}.jpg"
            sheet_path = out_dir / sheet_name
            built = build_contact_sheet(
                frames=chunk,
                output_path=sheet_path,
                tile_width=profile.body_tile_width,
                cols=min(5, max(1, len(chunk))),
                banner_title=f"BODY TIMELINE {s_idx + 1:02d}/{total_sheets:02d} — {telemetry.filename} ({len(shots)} shots, ASL {asl:.1f}s)",
                shot_motion_map=shot_motion_map,
            )
            if built:
                contact_sheet_paths.append(built)

    sheet_names = [p.name for p in contact_sheet_paths]
    pack_md_text = generate_pack_markdown(
        telemetry=telemetry,
        transcript=transcript,
        shots=shots,
        asl=asl,
        profile=profile,
        contact_sheets=sheet_names,
        detector_used=detector_used,
        visual_hook_ocr=visual_hook_ocr,
        ocr_warning=ocr_warning,
    )
    pack_md_path = out_dir / "pack_for_ai.md"
    pack_md_path.write_text(pack_md_text, encoding="utf-8")

    elapsed = round(time.perf_counter() - t0, 2)
    meta_json_path = write_meta_json(
        output_dir=out_dir,
        sha256_hex=sha256_hex,
        profile=profile,
        detector_used=detector_used,
        telemetry=telemetry,
        transcript=transcript,
        shots=shots,
        asl=asl,
        contact_sheets=sheet_names,
        elapsed_sec=elapsed,
        visual_hook_ocr=visual_hook_ocr,
        ocr_warning=ocr_warning,
    )

    return UnpackOutcome(
        video_path=video_path,
        output_dir=out_dir,
        cached=False,
        elapsed_sec=elapsed,
        pack_md_path=pack_md_path,
        meta_json_path=meta_json_path,
        contact_sheets=contact_sheet_paths,
        keyframes_dir=keyframes_dir,
        shots_count=len(shots),
        video_type=telemetry.video_type,
        hook_tag=transcript.hook_tag,
        avg_wps=transcript.avg_wps,
        visual_hook_ocr=visual_hook_ocr,
    )
