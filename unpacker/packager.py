"""Layer 6 — AI-Ready Asset Packager v2.3 (Contact Sheets, pack_for_ai.md, meta.json, SHA256 cache)."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import cv2
from PIL import Image, ImageDraw, ImageFont

from . import __version__
from .config import UnpackProfile
from .frames import ExtractedFrame
from .shots import Shot
from .telemetry import TelemetryResult
from .transcription import TranscriptResult


def compute_file_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_cached(output_dir: Path, sha256_hex: str, mode: str) -> bool:
    meta_path = output_dir / "meta.json"
    pack_path = output_dir / "pack_for_ai.md"
    if not meta_path.exists() or not pack_path.exists():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return (
            meta.get("version") == __version__
            and meta.get("sha256") == sha256_hex
            and meta.get("profile") == mode
        )
    except Exception:
        return False


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _format_mmss(sec: float) -> str:
    mins = int(sec // 60)
    rem = sec % 60.0
    return f"{mins:02d}:{rem:04.1f}"


def build_contact_sheet(
    frames: List[ExtractedFrame],
    output_path: Path,
    tile_width: int,
    cols: int,
    banner_title: str,
    shot_motion_map: Dict[str, str] | None = None,
) -> Path | None:
    """Render a crisp dark-charcoal Editorial contact sheet with per-tile metadata badges."""
    if not frames:
        return None

    first_h, first_w = frames[0].image_bgr.shape[:2]
    aspect = first_h / max(1, first_w)
    tile_h = max(80, int(round(tile_width * aspect)))

    pad = 8
    header_h = 34
    label_bar_h = 26
    rows = math.ceil(len(frames) / cols)

    canvas_w = pad + cols * (tile_width + pad)
    canvas_h = header_h + pad + rows * (tile_h + label_bar_h + pad)

    sheet = Image.new("RGB", (canvas_w, canvas_h), (10, 10, 11))
    draw = ImageDraw.Draw(sheet)
    font_header = _load_font(15)
    font_tile = _load_font(12)

    draw.rectangle([(0, 0), (canvas_w, header_h)], fill=(17, 17, 19))
    draw.line([(0, header_h), (canvas_w, header_h)], fill=(34, 34, 40), width=1)
    draw.text((pad + 2, 9), banner_title, fill=(237, 234, 228), font=font_header)

    for idx, ef in enumerate(frames):
        r = idx // cols
        c = idx % cols
        x = pad + c * (tile_width + pad)
        y = header_h + pad + r * (tile_h + label_bar_h + pad)

        rgb = cv2.cvtColor(ef.image_bgr, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb).resize((tile_width, tile_h), Image.Resampling.LANCZOS)
        sheet.paste(pil_img, (x, y))

        bar_y0 = y + tile_h
        bar_y1 = bar_y0 + label_bar_h
        draw.rectangle([(x, bar_y0), (x + tile_width, bar_y1)], fill=(17, 17, 19))
        draw.rectangle([(x, y), (x + tile_width, bar_y1)], outline=(34, 34, 40), width=1)

        if ef.role == "HOOK":
            caption = ef.label
        else:
            motion_short = ""
            if shot_motion_map and ef.shot_id in shot_motion_map:
                raw_m = shot_motion_map[ef.shot_id]
                motion_short = raw_m.split(" / ")[0].replace("HANDHELD ARC SWAY", "ARC SWAY")
            caption = f"{ef.label} | {ef.timestamp:.1f}s"
            if motion_short:
                caption = f"{ef.label} | {motion_short}"

        max_chars = max(18, tile_width // 8)
        if len(caption) > max_chars:
            caption = caption[: max_chars - 1] + "…"

        accent = (52, 179, 123) if ef.role in ("HOOK", "START") else (237, 234, 228)
        draw.text((x + 6, bar_y0 + 6), caption, fill=accent, font=font_tile)

    sheet.save(output_path, format="JPEG", quality=85, optimize=True)
    return output_path


def generate_pack_markdown(
    telemetry: TelemetryResult,
    transcript: TranscriptResult,
    shots: List[Shot],
    asl: float,
    profile: UnpackProfile,
    contact_sheets: List[str],
    detector_used: str,
    visual_hook_ocr: str = "",
    ocr_warning: Optional[str] = None,
) -> str:
    """Generate pack_for_ai.md v2.3 with Audio Energy & SFX Spikes."""
    fw_str = "N/A (No Audio)"
    if telemetry.first_word_delay is not None:
        tag = "DEAD AIR WARN (>0.5s)" if telemetry.first_word_warning else "Instant"
        fw_str = f"{telemetry.first_word_delay:.2f}s ({tag})"

    if telemetry.silence_pockets:
        pockets_str = ", ".join(
            f"{p.start:.1f}s–{p.end:.1f}s ({p.duration:.1f}s)" for p in telemetry.silence_pockets[:8]
        )
    else:
        pockets_str = "None (continuous delivery)"

    if telemetry.sfx_spikes:
        sfx_str = ", ".join(f"{s.timestamp:.1f}s (+{s.jump_db:.0f}dB)" for s in telemetry.sfx_spikes[:10])
    else:
        sfx_str = "None"

    loud_str = f"{telemetry.avg_loudness_db} dBFS" if telemetry.avg_loudness_db is not None else "N/A"
    hook_quote = f'"{transcript.hook_text}"' if transcript.hook_text else '"(No speech detected in 0–3.5s)"'
    ocr_hook_str = f'"{visual_hook_ocr}"' if visual_hook_ocr else "None detected"

    lines: List[str] = [
        f"# VIDEO UNPACK: {telemetry.filename}",
        "",
        f"- **Duration:** {telemetry.duration:.1f}s | **Type:** {telemetry.video_type} | **Resolution:** {telemetry.width}x{telemetry.height} ({telemetry.aspect_ratio}, {telemetry.fps} fps) | **Shots:** {len(shots)} (Avg {asl:.1f}s/shot)",
        f"- **Avg Speech Rate:** {transcript.avg_wps:.2f} wps ({transcript.pacing_label}) | **First Word:** {fw_str} | **Avg Loudness:** {loud_str}",
        f"- **Spoken Hook (0–3.5s):** {hook_quote} -> `{transcript.hook_tag}`",
        f"- **Visual Text Hook (OCR 0–3.5s):** {ocr_hook_str}",
        f"- **Silence / ASMR Pockets (>=0.6s):** {pockets_str}",
        f"- **Audio SFX / Energy Spikes:** {sfx_str}",
        f"- **Profile & Detector:** `{profile.name}` | {detector_used}",
        f"- **Visual Assets:** {', '.join(f'`{name}`' for name in contact_sheets)}",
    ]

    if transcript.warning:
        lines.append(f"- **ASR Notice:** {transcript.warning}")
    if ocr_warning:
        lines.append(f"- **OCR Notice:** {ocr_warning}")

    static_warns = [s.shot_id for s in shots if s.static_risk or s.mute_scrub_warn]
    if static_warns:
        lines.append(f"- **Engagement Warnings:** Static/Mute-Scrub risk at {', '.join(static_warns)}")

    lines.extend([
        "",
        "## SHOT-BY-SHOT TIMELINE",
        "",
        "| Shot | Time | Dur | Shot Scale & Lighting | Camera Motion | Audio & SFX | WPS | Spoken Dialogue | On-Screen Text (OCR) | Start Keyframe |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])

    for s in shots:
        time_span = f"{_format_mmss(s.start)}–{_format_mmss(s.end)}"
        scale_cell = f"{s.shot_scale} ({s.lighting_dna})"
        motion_cell = s.camera_motion
        flags = []
        if s.static_risk:
            flags.append("STATIC_RISK")
        if s.mute_scrub_warn:
            flags.append("MUTE-SCRUB WARN")
        if flags:
            motion_cell = f"{motion_cell} [{' · '.join(flags)}]"

        audio_cell = s.audio_energy
        if s.sfx_spikes:
            spikes_txt = ", ".join(f"{t:.1f}s" for t in s.sfx_spikes[:3])
            audio_cell = f"{audio_cell} · SFX@{spikes_txt}"

        dlg = s.dialogue.replace("|", "\\|").replace("\n", " ").strip()
        dlg_cell = f'"{dlg}"' if dlg else "—"
        ocr_clean = s.on_screen_text.replace("|", "\\|").replace("\n", " ").strip()
        ocr_cell = f'"{ocr_clean}"' if ocr_clean else "—"
        kf_cell = f"`{s.start_keyframe}`" if s.start_keyframe else "—"

        lines.append(
            f"| {s.shot_id} | {time_span} | {s.duration:.1f}s | {scale_cell} | {motion_cell} | {audio_cell} | {s.wps:.1f} | {dlg_cell} | {ocr_cell} | {kf_cell} |"
        )

    if transcript.full_text:
        lines.extend([
            "",
            "## FULL TRANSCRIPT",
            "",
            transcript.full_text,
        ])

    lines.append("")
    return "\n".join(lines)


def write_meta_json(
    output_dir: Path,
    sha256_hex: str,
    profile: UnpackProfile,
    detector_used: str,
    telemetry: TelemetryResult,
    transcript: TranscriptResult,
    shots: List[Shot],
    asl: float,
    contact_sheets: List[str],
    elapsed_sec: float,
    visual_hook_ocr: str = "",
    ocr_warning: Optional[str] = None,
) -> Path:
    meta = {
        "version": __version__,
        "unpacked_at": datetime.now(timezone.utc).isoformat(),
        "sha256": sha256_hex,
        "profile": profile.name,
        "detector": detector_used,
        "elapsed_sec": round(elapsed_sec, 2),
        "visual_hook_ocr": visual_hook_ocr,
        "ocr_warning": ocr_warning,
        "telemetry": telemetry.to_dict(),
        "transcript": transcript.to_dict(),
        "shots_summary": {
            "total_shots": len(shots),
            "average_shot_length": asl,
            "static_risk_shots": [s.shot_id for s in shots if s.static_risk],
            "mute_scrub_warn_shots": [s.shot_id for s in shots if s.mute_scrub_warn],
        },
        "shots": [s.to_dict() for s in shots],
        "assets": {
            "pack_for_ai": "pack_for_ai.md",
            "contact_sheets": contact_sheets,
            "keyframes_dir": "keyframes_start",
        },
    }
    meta_path = output_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta_path
