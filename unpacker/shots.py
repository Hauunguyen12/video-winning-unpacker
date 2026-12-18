"""Layer 3 — Adaptive Shot Segmentation (PySceneDetect + OpenCV fallback)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Tuple

import cv2

from .config import STATIC_RISK_DURATION_SEC


@dataclass
class Shot:
    index: int
    shot_id: str
    start: float
    end: float
    duration: float
    camera_motion: str = "STEADY / STATIC"
    motion_score: float = 0.0
    shot_scale: str = "UNKNOWN"
    face_ratio_pct: float = 0.0
    lighting_dna: str = "—"
    audio_energy: str = "MODERATE"
    sfx_spikes: List[float] = field(default_factory=list)
    on_screen_text: str = ""
    static_risk: bool = False
    mute_scrub_warn: bool = False
    words_count: int = 0
    wps: float = 0.0
    dialogue: str = ""
    start_keyframe: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _detect_with_pyscenedetect(video_path: Path, threshold: float) -> List[Tuple[float, float]]:
    from scenedetect import ContentDetector, open_video
    from scenedetect.scene_manager import SceneManager

    video = open_video(str(video_path))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=8))
    manager.detect_scenes(video=video, show_progress=False)
    scene_list = manager.get_scene_list()
    return [(round(s.get_seconds(), 2), round(e.get_seconds(), 2)) for s, e in scene_list]


def _detect_with_opencv_fallback(video_path: Path, threshold: float, duration: float) -> List[Tuple[float, float]]:
    """Lightweight HSV histogram difference fallback when scenedetect is not installed."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return [(0.0, round(duration, 2))]

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, int(round(fps / 6.0)))
    prev_hist = None
    cuts = [0.0]
    last_cut_sec = 0.0
    dist_thresh = 0.34 if threshold <= 23.0 else 0.42

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_idx % step == 0:
            small = cv2.resize(frame, (160, 90))
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist)
            t_sec = frame_idx / fps
            if prev_hist is not None and (t_sec - last_cut_sec) >= 0.45:
                dist = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                if dist >= dist_thresh:
                    cuts.append(round(t_sec, 2))
                    last_cut_sec = t_sec
            prev_hist = hist
        frame_idx += 1

    cap.release()
    if duration - cuts[-1] >= 0.25:
        cuts.append(round(duration, 2))
    elif len(cuts) == 1:
        cuts.append(round(duration, 2))
    else:
        cuts[-1] = round(duration, 2)

    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def segment_shots(video_path: Path, duration: float, threshold: float = 27.0) -> tuple[List[Shot], float, str]:
    """Detect hard jump cuts and return (shots, average_shot_length, detector_used)."""
    detector_used = "PySceneDetect (ContentDetector)"
    try:
        intervals = _detect_with_pyscenedetect(video_path, threshold)
    except Exception:
        detector_used = "OpenCV HSV Fallback"
        intervals = _detect_with_opencv_fallback(video_path, threshold, duration)

    if not intervals:
        intervals = [(0.0, round(duration, 2))]

    shots: List[Shot] = []
    for idx, (st, en) in enumerate(intervals, start=1):
        dur = round(max(0.05, en - st), 2)
        shots.append(
            Shot(
                index=idx,
                shot_id=f"S{idx:02d}",
                start=st,
                end=en,
                duration=dur,
                static_risk=dur > STATIC_RISK_DURATION_SEC,
            )
        )

    asl = round(sum(s.duration for s in shots) / len(shots), 2) if shots else round(duration, 2)
    return shots, asl, detector_used
