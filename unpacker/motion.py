"""Layer 5 — Optical Flow Camera Motion Classifier (OpenCV CPU — Free 100%)."""

from __future__ import annotations

from typing import Dict, List, Tuple

import cv2
import numpy as np

from .config import MUTE_SCRUB_WARN_SEC, STATIC_RISK_DURATION_SEC
from .shots import Shot


def _border_mask(h: int, w: int) -> np.ndarray:
    """
    Create a boolean mask emphasizing background/border bands (outer 25% ring)
    to reduce false motion from center speaker hands/face.
    """
    mask = np.ones((h, w), dtype=bool)
    y0, y1 = int(h * 0.24), int(h * 0.76)
    x0, x1 = int(w * 0.24), int(w * 0.76)
    mask[y0:y1, x0:x1] = False
    return mask


def _compute_pair_flow_metrics(img_a: np.ndarray, img_b: np.ndarray) -> Tuple[float, float, float, float]:
    """
    Compute Farneback dense optical flow on a fast 240px-wide grayscale proxy.
    Returns (median_dx, median_dy, radial_divergence, median_magnitude) on border pixels.
    """
    target_w = 240
    h0, w0 = img_a.shape[:2]
    scale = target_w / max(1, w0)
    target_h = max(32, int(round(h0 * scale)))

    g1 = cv2.cvtColor(cv2.resize(img_a, (target_w, target_h)), cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(cv2.resize(img_b, (target_w, target_h)), cv2.COLOR_BGR2GRAY)

    flow = cv2.calcOpticalFlowFarneback(
        g1, g2, None,
        pyr_scale=0.5,
        levels=3,
        winsize=15,
        iterations=3,
        poly_n=5,
        poly_sigma=1.2,
        flags=0,
    )

    h, w = g1.shape
    mask = _border_mask(h, w)
    fx = flow[..., 0][mask]
    fy = flow[..., 1][mask]

    med_dx = float(np.median(fx))
    med_dy = float(np.median(fy))
    mag = np.sqrt(fx * fx + fy * fy)
    med_mag = float(np.median(mag))

    # Radial divergence relative to frame center
    yy, xx = np.mgrid[0:h, 0:w]
    rx = (xx - w / 2.0) / (w / 2.0)
    ry = (yy - h / 2.0) / (h / 2.0)
    r_norm = np.sqrt(rx * rx + ry * ry) + 1e-6
    ux = (rx / r_norm)[mask]
    uy = (ry / r_norm)[mask]

    # Positive dot product = vectors radiating outward from center (PUSH-IN / DOLLY-IN)
    radial = fx * ux + fy * uy
    divergence = float(np.median(radial))

    return med_dx, med_dy, divergence, med_mag


def classify_shot_motion(frames: List[np.ndarray], duration: float) -> Tuple[str, float]:
    """Classify shot camera motion into LEGO Camera vocabulary."""
    if len(frames) < 2:
        return "STEADY / STATIC", 0.0

    # Pick representative pairs: Start->Mid and Mid->End (or Start->End if only 2 frames)
    if len(frames) == 2:
        pairs = [(frames[0], frames[1])]
    else:
        mid_idx = len(frames) // 2
        pairs = [(frames[0], frames[mid_idx]), (frames[mid_idx], frames[-1])]

    metrics = [_compute_pair_flow_metrics(a, b) for a, b in pairs]
    dxs = [m[0] for m in metrics]
    dys = [m[1] for m in metrics]
    divs = [m[2] for m in metrics]
    mags = [m[3] for m in metrics]

    avg_dx = float(np.mean(dxs))
    avg_dy = float(np.mean(dys))
    avg_div = float(np.mean(divs))
    avg_mag = float(np.mean(mags))

    # Detect handheld sway: dx reverses sign gently between Start->Mid and Mid->End
    sway_detected = (
        len(dxs) >= 2
        and (dxs[0] * dxs[1] < 0)
        and (max(abs(dxs[0]), abs(dxs[1])) >= 0.45)
        and (max(abs(dxs[0]), abs(dxs[1])) <= 6.5)
    )

    labels: List[str] = []

    if avg_div > 0.65:
        labels.append("PUSH-IN / DOLLY-IN")
    elif avg_div < -0.65:
        labels.append("PULL-BACK")

    if abs(avg_dx) >= 1.25 and abs(avg_dx) > abs(avg_dy) * 1.15:
        # Image shifts left -> camera pans left-to-right
        labels.append("PAN LEFT-TO-RIGHT" if avg_dx < 0 else "PAN RIGHT-TO-LEFT")
    elif abs(avg_dy) >= 1.25 and abs(avg_dy) > abs(avg_dx) * 1.15:
        labels.append("TILT DOWN" if avg_dy < 0 else "TILT UP")

    if sway_detected:
        if labels:
            labels.append("SWAY")
        else:
            labels.append("HANDHELD ARC SWAY")

    if not labels:
        if avg_mag < 0.45:
            motion_str = "STEADY / STATIC"
        else:
            motion_str = "HANDHELD ARC SWAY"
    else:
        motion_str = " + ".join(labels)

    return motion_str, round(avg_mag, 2)


def analyze_shots_motion(
    shots: List[Shot],
    shot_flow_samples: Dict[str, List[np.ndarray]],
    enabled: bool = True,
) -> None:
    """Populate camera_motion, motion_score, static_risk, and mute_scrub_warn in-place."""
    for shot in shots:
        if not enabled:
            shot.camera_motion = "FAST-SCAN (SKIPPED)"
            shot.motion_score = 0.0
            shot.static_risk = shot.duration > STATIC_RISK_DURATION_SEC
            shot.mute_scrub_warn = False
            continue

        samples = shot_flow_samples.get(shot.shot_id, [])
        motion_label, score = classify_shot_motion(samples, shot.duration)
        shot.camera_motion = motion_label
        shot.motion_score = score

        is_static = motion_label == "STEADY / STATIC"
        shot.static_risk = is_static and shot.duration > STATIC_RISK_DURATION_SEC
        shot.mute_scrub_warn = is_static and shot.duration > MUTE_SCRUB_WARN_SEC
