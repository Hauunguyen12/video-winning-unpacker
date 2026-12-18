"""Upgrade #2 — Shot Scale, Subject / Hand-Prop Classifier & Lighting DNA (MediaPipe + OpenCV fallback)."""

from __future__ import annotations

from typing import Dict, List, Tuple

import cv2
import numpy as np

from .frames import ExtractedFrame
from .shots import Shot

_FACE_CASCADE = None


def _get_haar_face():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        xml = Path_haar = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        _FACE_CASCADE = cv2.CascadeClassifier(xml)
    return _FACE_CASCADE


def analyze_lighting_dna(frame_bgr: np.ndarray) -> str:
    """Compute concise brightness, contrast, and warm/cool lighting tag for @image_3 ref."""
    small = cv2.resize(frame_bgr, (160, 160))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    v_chan = hsv[..., 2].astype(np.float32)
    mean_v = float(np.mean(v_chan))
    std_v = float(np.std(v_chan))

    if mean_v >= 160:
        bright = "Bright"
    elif mean_v >= 95:
        bright = "Balanced"
    else:
        bright = "Moody"

    contrast = "High-Contrast" if std_v >= 62 else "Soft"

    b_mean = float(np.mean(small[..., 0]))
    r_mean = float(np.mean(small[..., 2]))
    diff = r_mean - b_mean
    if diff > 14:
        temp = "Warm"
    elif diff < -14:
        temp = "Cool"
    else:
        temp = "Neutral"

    return f"{bright} · {temp} · {contrast}"


def _detect_with_mediapipe(frame_bgr: np.ndarray) -> Tuple[float, bool] | None:
    """Return (max_face_area_ratio, has_hands) using MediaPipe, or None if unavailable."""
    try:
        import mediapipe as mp

        if not hasattr(mp, "solutions"):
            return None
    except Exception:
        return None

    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    face_ratio = 0.0
    has_hands = False

    with mp.solutions.face_detection.FaceDetection(
        model_selection=0, min_detection_confidence=0.55
    ) as fd:
        res = fd.process(rgb)
        if res.detections:
            for det in res.detections:
                bb = det.location_data.relative_bounding_box
                area = max(0.0, float(bb.width)) * max(0.0, float(bb.height))
                if area > face_ratio:
                    face_ratio = area

    with mp.solutions.hands.Hands(
        static_image_mode=True, max_num_hands=2, min_detection_confidence=0.55
    ) as hd:
        hres = hd.process(rgb)
        if hres.multi_hand_landmarks:
            has_hands = True

    return face_ratio, has_hands


def _detect_with_opencv_fallback(frame_bgr: np.ndarray) -> Tuple[float, bool]:
    """Lightweight OpenCV Haar face + skin-ratio heuristic fallback when MediaPipe isn't installed."""
    h, w = frame_bgr.shape[:2]
    scale = 360.0 / max(1, max(h, w))
    small = cv2.resize(frame_bgr, (max(32, int(w * scale)), max(32, int(h * scale))))
    sh, sw = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    face_ratio = 0.0
    cascade = _get_haar_face()
    if cascade is not None and not cascade.empty():
        faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(28, 28))
        for (_, _, fw, fh) in faces:
            area = (fw * fh) / float(sw * sh)
            if area > face_ratio:
                face_ratio = area

    # Simple skin-tone presence in lower-center region as coarse hand-demo hint when no face
    has_hands = False
    if face_ratio == 0.0:
        ycrcb = cv2.cvtColor(small, cv2.COLOR_BGR2YCrCb)
        roi = ycrcb[int(sh * 0.35) : int(sh * 0.90), int(sw * 0.15) : int(sw * 0.85)]
        mask = cv2.inRange(roi, np.array([60, 133, 77]), np.array([255, 173, 127]))
        skin_ratio = float(np.count_nonzero(mask)) / max(1.0, float(mask.size))
        if 0.06 <= skin_ratio <= 0.48:
            has_hands = True

    return face_ratio, has_hands


def classify_frame_subject(frame_bgr: np.ndarray) -> Tuple[str, float, str]:
    """Classify a frame into Shot Scale / Subject tag + face_ratio + lighting_dna."""
    mp_out = _detect_with_mediapipe(frame_bgr)
    if mp_out is not None:
        face_ratio, has_hands = mp_out
    else:
        face_ratio, has_hands = _detect_with_opencv_fallback(frame_bgr)

    if face_ratio >= 0.08:
        base = "TALKING_HEAD (CU)"
    elif face_ratio >= 0.025:
        base = "TALKING_HEAD (MCU)"
    elif face_ratio > 0.0:
        base = "TALKING_HEAD (WS)"
    else:
        base = ""

    if base and has_hands:
        tag = f"{base} + HAND_DEMO"
    elif base:
        tag = base
    elif has_hands:
        tag = "HAND_DEMO"
    else:
        tag = "PRODUCT / B-ROLL"

    lighting = analyze_lighting_dna(frame_bgr)
    return tag, round(face_ratio * 100.0, 1), lighting


def analyze_shots_framing(
    shots: List[Shot],
    body_frames: List[ExtractedFrame],
) -> None:
    """Populate shot_scale, face_ratio_pct, and lighting_dna for each shot."""
    start_frame_map: Dict[str, np.ndarray] = {}
    for bf in body_frames:
        if bf.role == "START" and bf.shot_id and bf.shot_id not in start_frame_map:
            start_frame_map[bf.shot_id] = bf.image_bgr

    for shot in shots:
        img = start_frame_map.get(shot.shot_id)
        if img is None:
            shot.shot_scale = "UNKNOWN"
            shot.lighting_dna = "—"
            continue
        tag, face_pct, lighting = classify_frame_subject(img)
        shot.shot_scale = tag
        shot.face_ratio_pct = face_pct
        shot.lighting_dna = lighting
