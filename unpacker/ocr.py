"""Upgrade #1 — Caption-Focused On-Screen Text & Visual Hook OCR (RapidOCR ONNX CPU)."""

from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .frames import ExtractedFrame

_OCR_ENGINE = None
_OCR_INIT_FAILED = False


def _get_ocr_engine():
    global _OCR_ENGINE, _OCR_INIT_FAILED
    if _OCR_INIT_FAILED:
        return None
    if _OCR_ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR

            _OCR_ENGINE = RapidOCR()
        except Exception:
            _OCR_INIT_FAILED = True
            return None
    return _OCR_ENGINE


def _clean_ocr_lines(lines: List[str]) -> str:
    seen = set()
    cleaned: List[str] = []
    for raw in lines:
        text = re.sub(r"\s+", " ", raw).strip()
        if len(text) < 2:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return " · ".join(cleaned)


def _is_caption_box(box: list, img_h: int, img_w: int) -> bool:
    """
    Universal filter to keep real on-screen captions / Text Hooks while rejecting
    tiny, tilted, or edge-cropped background bottle/appliance labels.
    """
    if not box or len(box) < 4:
        return True
    try:
        pts = [(float(p[0]), float(p[1])) for p in box[:4]]
    except Exception:
        return True

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cy_ratio = (sum(ys) / 4.0) / max(1.0, float(img_h))
    # Safe caption vertical zone (skip top status bar & bottom TikTok/Reels UI)
    if not (0.08 <= cy_ratio <= 0.88):
        return False

    # Box height >= 2.2% of frame height (filters out small background bottle labels)
    left_h = math.hypot(pts[3][0] - pts[0][0], pts[3][1] - pts[0][1])
    right_h = math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1])
    box_h = max(left_h, right_h)
    if (box_h / max(1.0, float(img_h))) < 0.022:
        return False

    # Reject strongly tilted/vertical labels (> ~15 deg) common on angled jars/bottles
    dx = abs(pts[1][0] - pts[0][0])
    dy = abs(pts[1][1] - pts[0][1])
    if dx < 2.0 or (dy / dx) > 0.27:
        return False

    return True


def run_ocr_on_frame(frame_bgr: np.ndarray, min_conf: float = 0.72) -> str:
    """Run RapidOCR on a single BGR frame, keeping only clean horizontal captions/hooks."""
    engine = _get_ocr_engine()
    if engine is None:
        return ""

    h, w = frame_bgr.shape[:2]
    if h > 720:
        scale = 720.0 / h
        img = cv2.resize(frame_bgr, (int(w * scale), 720))
    else:
        img = frame_bgr

    img_h, img_w = img.shape[:2]
    try:
        result, _ = engine(img)
    except Exception:
        return ""

    if not result:
        return ""

    texts: List[str] = []
    for item in result:
        if len(item) >= 3:
            box, text, conf = item[0], str(item[1]), float(item[2])
            if conf >= min_conf and _is_caption_box(box, img_h, img_w):
                texts.append(text)
    return _clean_ocr_lines(texts)


def extract_on_screen_text(
    hook_frames: List[ExtractedFrame],
    body_frames: List[ExtractedFrame],
    enabled: bool = True,
) -> Tuple[str, Dict[str, str], Optional[str]]:
    """Extract clean Visual Hook OCR (0–3.5s) and per-shot caption OCR."""
    if not enabled:
        return "", {}, "OCR bị tắt (--no-ocr)."

    engine = _get_ocr_engine()
    if engine is None:
        return (
            "",
            {},
            "Chưa cài `rapidocr-onnxruntime` (pip install rapidocr-onnxruntime). Đã bỏ qua On-Screen OCR.",
        )

    hook_candidates = [f for f in hook_frames if f.timestamp <= 3.6]
    if len(hook_candidates) > 3:
        idxs = sorted({0, len(hook_candidates) // 2, len(hook_candidates) - 1})
        hook_candidates = [hook_candidates[i] for i in idxs]

    hook_texts: List[str] = []
    for hf in hook_candidates:
        t = run_ocr_on_frame(hf.image_bgr)
        if t:
            hook_texts.extend(t.split(" · "))
    visual_hook_text = _clean_ocr_lines(hook_texts)

    shot_ocr_map: Dict[str, str] = {}
    for bf in body_frames:
        if bf.role == "START" and bf.shot_id and bf.shot_id not in shot_ocr_map:
            shot_ocr_map[bf.shot_id] = run_ocr_on_frame(bf.image_bgr)

    return visual_hook_text, shot_ocr_map, None
