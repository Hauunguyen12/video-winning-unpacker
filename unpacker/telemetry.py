"""Layer 1 — Telemetry, Silence Pockets & Audio Energy / SFX Spike Intelligence."""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from .config import (
    ASMR_SILENCE_MIN_SEC,
    FIRST_WORD_DEAD_AIR_SEC,
    SILENCE_NOISE_DB,
    classify_video_type,
)

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0


@dataclass
class SilencePocket:
    start: float
    end: float
    duration: float


@dataclass
class SfxSpike:
    timestamp: float
    db: float
    jump_db: float


@dataclass
class TelemetryResult:
    filename: str
    duration: float
    fps: float
    width: int
    height: int
    aspect_ratio: str
    bitrate_kbps: int
    has_audio: bool
    video_type: str
    first_word_delay: Optional[float] = None
    first_word_warning: bool = False
    silence_pockets: List[SilencePocket] = field(default_factory=list)
    avg_loudness_db: Optional[float] = None
    sfx_spikes: List[SfxSpike] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["silence_pockets"] = [asdict(p) for p in self.silence_pockets]
        data["sfx_spikes"] = [asdict(s) for s in self.sfx_spikes]
        return data


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 30.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        try:
            den_f = float(den)
            return round(float(num) / den_f, 3) if den_f else 30.0
        except ValueError:
            return 30.0
    try:
        return round(float(rate_str), 3)
    except ValueError:
        return 30.0


def _compute_aspect_ratio(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "unknown"
    g = math.gcd(width, height)
    rw, rh = width // g, height // g
    ratio = width / height
    if abs(ratio - 9 / 16) < 0.03:
        return "9:16"
    if abs(ratio - 16 / 9) < 0.03:
        return "16:9"
    if abs(ratio - 4 / 5) < 0.03:
        return "4:5"
    if abs(ratio - 1.0) < 0.03:
        return "1:1"
    return f"{rw}:{rh}"


def detect_silence_pockets(
    video_path: Path,
    total_duration: float,
    noise_db: float = SILENCE_NOISE_DB,
    min_duration: float = ASMR_SILENCE_MIN_SEC,
) -> List[SilencePocket]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i", str(video_path),
        "-af", f"silencedetect=noise={noise_db}dB:d={min_duration}",
        "-f", "null",
        "-",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_WIN_NO_WINDOW,
        )
        stderr = proc.stderr or ""
    except Exception:
        return []

    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", stderr)]

    pockets: List[SilencePocket] = []
    for idx, st in enumerate(starts):
        en = ends[idx] if idx < len(ends) else total_duration
        dur = round(max(0.0, en - st), 2)
        if dur >= min_duration:
            pockets.append(SilencePocket(start=round(st, 2), end=round(en, 2), duration=dur))
    return pockets


def analyze_audio_energy(
    video_path: Path,
    sample_rate: int = 8000,
    window_sec: float = 0.20,
) -> Tuple[Optional[float], List[SfxSpike], List[Tuple[float, float]]]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(video_path),
        "-vn",
        "-ac", "1",
        "-ar", str(sample_rate),
        "-f", "s16le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, creationflags=_WIN_NO_WINDOW)
    if proc.returncode != 0 or not proc.stdout:
        return None, [], []

    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size < sample_rate * 0.2:
        return None, [], []

    win_len = max(1, int(sample_rate * window_sec))
    num_wins = samples.size // win_len
    trimmed = samples[: num_wins * win_len].reshape(num_wins, win_len)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-10)
    dbs = 20.0 * np.log10(rms)

    avg_db = round(float(np.mean(dbs)), 1)
    envelope = [(round(i * window_sec, 2), round(float(dbs[i]), 1)) for i in range(num_wins)]

    spikes: List[SfxSpike] = []
    last_spike_t = -10.0
    for i in range(1, num_wins):
        t = round(i * window_sec, 2)
        prev_slice = dbs[max(0, i - 5) : i]
        baseline = float(np.median(prev_slice))
        jump = float(dbs[i] - baseline)
        if jump >= 7.5 and dbs[i] >= -26.0 and (t - last_spike_t) >= 0.65:
            spikes.append(SfxSpike(timestamp=t, db=round(float(dbs[i]), 1), jump_db=round(jump, 1)))
            last_spike_t = t

    return avg_db, spikes[:24], envelope


def classify_shot_energy(envelope: List[Tuple[float, float]], start: float, end: float) -> str:
    if not envelope:
        return "NO_AUDIO"
    vals = [db for t, db in envelope if start <= t < end]
    if not vals:
        return "MODERATE"
    mean_db = float(np.mean(vals))
    if mean_db >= -16.0:
        return "HIGH_ENERGY"
    if mean_db >= -27.0:
        return "MODERATE"
    return "SOFT / ASMR"


def probe_video(video_path: Path) -> Tuple[TelemetryResult, List[Tuple[float, float]]]:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        creationflags=_WIN_NO_WINDOW,
    )
    info = json.loads(proc.stdout)

    fmt = info.get("format", {})
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration = float(fmt.get("duration") or v_stream.get("duration") or 0.0)
    fps = _parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "30/1")
    width = int(v_stream.get("width") or 0)
    height = int(v_stream.get("height") or 0)
    bitrate_bps = int(fmt.get("bit_rate") or v_stream.get("bit_rate") or 0)
    has_audio = a_stream is not None

    pockets: List[SilencePocket] = []
    avg_db: Optional[float] = None
    sfx_spikes: List[SfxSpike] = []
    envelope: List[Tuple[float, float]] = []

    if has_audio and duration > 0:
        pockets = detect_silence_pockets(video_path, duration)
        avg_db, sfx_spikes, envelope = analyze_audio_energy(video_path)

    first_word_delay = 0.0
    if pockets and pockets[0].start <= 0.08:
        first_word_delay = round(pockets[0].end, 2)

    telemetry = TelemetryResult(
        filename=video_path.name,
        duration=round(duration, 2),
        fps=fps,
        width=width,
        height=height,
        aspect_ratio=_compute_aspect_ratio(width, height),
        bitrate_kbps=round(bitrate_bps / 1000) if bitrate_bps else 0,
        has_audio=has_audio,
        video_type=classify_video_type(duration),
        first_word_delay=first_word_delay if has_audio else None,
        first_word_warning=(first_word_delay > FIRST_WORD_DEAD_AIR_SEC) if has_audio else False,
        silence_pockets=pockets,
        avg_loudness_db=avg_db,
        sfx_spikes=sfx_spikes,
    )
    return telemetry, envelope


def update_first_word_from_asr(telemetry: TelemetryResult, first_word_start: Optional[float]) -> None:
    if first_word_start is None:
        return
    telemetry.first_word_delay = round(max(0.0, first_word_start), 2)
    telemetry.first_word_warning = telemetry.first_word_delay > FIRST_WORD_DEAD_AIR_SEC
