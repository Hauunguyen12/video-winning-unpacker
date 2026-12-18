"""Layer 4 — Hybrid Smart Frame Extraction + Anti-Blur Sharpness Picker (Hard Shot-Boundary Clamp)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .config import UnpackProfile
from .shots import Shot


@dataclass
class ExtractedFrame:
    label: str
    timestamp: float
    image_bgr: np.ndarray
    sharpness: float
    shot_id: str = ""
    role: str = ""  # "HOOK" | "START" | "MID" | "STEP" | "END"


def _laplacian_sharpness(frame_bgr: np.ndarray) -> float:
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if max(h, w) > 640:
        scale = 640.0 / max(h, w)
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)))
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _read_sharpest_frame_near(
    cap: cv2.VideoCapture,
    target_sec: float,
    fps: float,
    total_frames: int,
    window_sec: float,
    samples: int,
    min_sec: Optional[float] = None,
    max_sec: Optional[float] = None,
) -> tuple[np.ndarray | None, float, float]:
    """Compare 3–5 frames within ±window_sec, strictly clamped inside [min_sec, max_sec]."""
    if total_frames <= 0:
        return None, target_sec, 0.0

    min_idx = 0 if min_sec is None else max(0, int(round(min_sec * fps)))
    max_idx = total_frames - 1 if max_sec is None else min(total_frames - 1, int(round(max_sec * fps)))
    if max_idx < min_idx:
        max_idx = min_idx

    center_idx = max(min_idx, min(max_idx, int(round(target_sec * fps))))
    radius = max(1, int(round(window_sec * fps)))
    start_idx = max(min_idx, center_idx - radius)
    end_idx = min(max_idx, center_idx + radius)

    if samples <= 1 or start_idx >= end_idx:
        candidate_indices = [center_idx]
    else:
        candidate_indices = sorted(
            {int(round(v)) for v in np.linspace(start_idx, end_idx, num=samples)}
        )

    best_frame = None
    best_sharpness = -1.0
    best_sec = target_sec

    for idx in candidate_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
        score = _laplacian_sharpness(frame)
        if score > best_sharpness:
            best_sharpness = score
            best_frame = frame
            best_sec = round(idx / fps, 2) if fps > 0 else target_sec

    return best_frame, best_sec, round(max(0.0, best_sharpness), 1)


def _format_keyframe_name(shot_id: str, timestamp: float) -> str:
    mins = int(timestamp // 60)
    secs = timestamp % 60.0
    whole_sec = int(secs)
    tenths = int(round((secs - whole_sec) * 10))
    if tenths == 10:
        whole_sec += 1
        tenths = 0
    return f"{shot_id}_{mins:02d}m{whole_sec:02d}s{tenths}.jpg"


def _shot_safe_bounds(shot: Shot, total_duration: float) -> Tuple[float, float, float]:
    """
    Compute universal safe (safe_start, safe_end, clamp_max) strictly inside the shot
    so END frames and Optical Flow samples never bleed into the next shot.
    """
    dur = max(0.05, shot.duration)
    margin_start = min(0.12, dur * 0.15)
    margin_end = min(0.25, dur * 0.25)
    clamp_margin = min(0.20, dur * 0.20)

    safe_start = round(min(max(0.0, shot.start + margin_start), max(0.0, total_duration - 0.04)), 2)
    clamp_max = round(min(max(safe_start, shot.end - clamp_margin), max(0.0, total_duration - 0.04)), 2)
    safe_end = round(min(max(safe_start, shot.end - margin_end), clamp_max), 2)
    return safe_start, safe_end, clamp_max


def _plan_body_timestamps(shot: Shot, body_mode: str, safe_start: float, safe_end: float) -> List[Tuple[str, float]]:
    """Compute adaptive Start / Mid / End timestamps strictly within [safe_start, safe_end]."""
    dur = shot.duration
    if body_mode == "fast":
        return [("START", safe_start)]

    if dur < 1.2:
        return [("START", safe_start), ("END", safe_end)]

    if dur <= 10.0:
        if body_mode == "ultra":
            t_q1 = round(safe_start + (safe_end - safe_start) * 0.33, 2)
            t_q2 = round(safe_start + (safe_end - safe_start) * 0.66, 2)
            return [("START", safe_start), ("MID-1", t_q1), ("MID-2", t_q2), ("END", safe_end)]
        t_mid = round((safe_start + safe_end) / 2.0, 2)
        return [("START", safe_start), ("MID", t_mid), ("END", safe_end)]

    points: List[Tuple[str, float]] = [("START", safe_start)]
    step = 3.0 if body_mode == "ultra" else 4.0
    cursor = safe_start + step
    step_idx = 1
    while cursor < safe_end - 1.0:
        points.append((f"STEP-{step_idx}", round(cursor, 2)))
        cursor += step
        step_idx += 1
    points.append(("END", safe_end))
    return points


def extract_hybrid_frames(
    video_path: Path,
    duration: float,
    shots: List[Shot],
    profile: UnpackProfile,
    keyframes_dir: Path,
) -> tuple[List[ExtractedFrame], List[ExtractedFrame], Dict[str, List[np.ndarray]]]:
    """Extract Hook Zone frames, Body & Tail frames (clamped inside each shot), and 1080p Start keyframes."""
    keyframes_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Không thể mở video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or max(1, int(duration * fps)))

    # --- Zone 1: Hook Zone (0.0s -> min(duration, hook_duration_sec)) ---
    hook_frames: List[ExtractedFrame] = []
    hook_end = min(duration, profile.hook_duration_sec)
    hook_count = max(1, int(round(hook_end * profile.hook_fps)))
    hook_step = hook_end / hook_count if hook_count > 0 else 0.5

    for idx in range(hook_count):
        target_t = round(min(max(0.0, idx * hook_step + 0.05), max(0.0, duration - 0.05)), 2)
        frame, actual_t, sharp = _read_sharpest_frame_near(
            cap,
            target_t,
            fps,
            total_frames,
            window_sec=min(0.10, profile.sharpness_window_sec),
            samples=min(3, profile.sharpness_samples),
            min_sec=0.0,
            max_sec=max(0.0, duration - 0.04),
        )
        if frame is not None:
            hook_frames.append(
                ExtractedFrame(
                    label=f"H{idx + 1:02d} | {actual_t:05.2f}s",
                    timestamp=actual_t,
                    image_bgr=frame,
                    sharpness=sharp,
                    shot_id="HOOK",
                    role="HOOK",
                )
            )

    # --- Zone 2: Body & Tail (per Shot, strictly clamped to [safe_start, clamp_max]) ---
    body_frames: List[ExtractedFrame] = []
    shot_flow_samples: Dict[str, List[np.ndarray]] = {}

    for shot in shots:
        safe_start, safe_end, clamp_max = _shot_safe_bounds(shot, duration)
        planned = _plan_body_timestamps(shot, profile.body_mode, safe_start, safe_end)
        collected_for_flow: List[np.ndarray] = []

        for role, target_t in planned:
            frame, actual_t, sharp = _read_sharpest_frame_near(
                cap,
                target_t,
                fps,
                total_frames,
                window_sec=profile.sharpness_window_sec,
                samples=profile.sharpness_samples,
                min_sec=safe_start,
                max_sec=clamp_max,
            )
            if frame is None:
                continue

            if role == "START" and not shot.start_keyframe:
                kf_name = _format_keyframe_name(shot.shot_id, actual_t)
                kf_path = keyframes_dir / kf_name
                cv2.imwrite(str(kf_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 93])
                shot.start_keyframe = kf_name

            body_frames.append(
                ExtractedFrame(
                    label=f"{shot.shot_id} {role}",
                    timestamp=actual_t,
                    image_bgr=frame,
                    sharpness=sharp,
                    shot_id=shot.shot_id,
                    role=role,
                )
            )
            collected_for_flow.append(frame)

        if profile.extract_optical_flow and len(collected_for_flow) < 2 and shot.duration >= 0.4:
            for extra_t in (safe_start, round((safe_start + safe_end) / 2.0, 2), safe_end):
                f_extra, _, _ = _read_sharpest_frame_near(
                    cap, extra_t, fps, total_frames, 0.04, 1, min_sec=safe_start, max_sec=clamp_max
                )
                if f_extra is not None:
                    collected_for_flow.append(f_extra)

        shot_flow_samples[shot.shot_id] = collected_for_flow

    cap.release()
    return hook_frames, body_frames, shot_flow_samples
