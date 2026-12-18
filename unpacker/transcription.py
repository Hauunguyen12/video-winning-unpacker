"""Layer 2 — Word-Level Transcription & Pacing (Groq Whisper Large-v3-Turbo)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

from .config import classify_wps, suggest_hook_tag

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0


@dataclass
class WordTimestamp:
    word: str
    start: float
    end: float


@dataclass
class TranscriptResult:
    full_text: str = ""
    language: str = "unknown"
    words: List[WordTimestamp] = field(default_factory=list)
    total_words: int = 0
    avg_wps: float = 0.0
    pacing_label: str = "No Speech / ASMR"
    hook_text: str = ""
    hook_tag: str = "[ASMR / Visual-Only Hook]"
    first_word_start: Optional[float] = None
    asr_provider: str = "groq/whisper-large-v3-turbo"
    warning: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["words"] = [asdict(w) for w in self.words]
        return data


def extract_mono_mp3(video_path: Path, output_mp3: Path) -> Path:
    """Extract ultra-light 16kHz mono MP3 for fast Groq Whisper upload (silent on Windows)."""
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(video_path),
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-b:a", "48k",
        str(output_mp3),
    ]
    subprocess.run(
        cmd,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_WIN_NO_WINDOW,
    )
    return output_mp3


def transcribe_video(
    video_path: Path,
    duration_sec: float,
    has_audio: bool,
    api_key: Optional[str] = None,
    skip_asr: bool = False,
) -> TranscriptResult:
    """Run Groq Whisper Large-v3-Turbo with graceful fallback on audio/network/auth errors."""
    if skip_asr:
        return TranscriptResult(
            asr_provider="skipped",
            warning="ASR bị tắt (--no-asr). Bỏ qua bước trích lời thoại.",
        )
    if not has_audio:
        return TranscriptResult(
            asr_provider="none",
            warning="Video không có track âm thanh.",
        )

    resolved_key = (api_key or os.getenv("GROQ_API_KEY") or "").strip()
    if not resolved_key:
        return TranscriptResult(
            asr_provider="missing-key",
            warning="Thiếu GROQ_API_KEY (đặt trong .env hoặc nhập trong Cài đặt). Đã bỏ qua ASR.",
        )

    try:
        from groq import Groq
    except ImportError:
        return TranscriptResult(
            asr_provider="missing-sdk",
            warning="Chưa cài gói `groq` (pip install groq). Đã bỏ qua ASR.",
        )

    with tempfile.TemporaryDirectory(prefix="unpacker_asr_") as tmpdir:
        mp3_path = Path(tmpdir) / "audio_16k.mp3"
        try:
            extract_mono_mp3(video_path, mp3_path)
            if not mp3_path.exists() or mp3_path.stat().st_size == 0:
                return TranscriptResult(
                    asr_provider="audio-empty",
                    warning="Track âm thanh rỗng hoặc không đọc được. Đã bỏ qua ASR và tiếp tục bóc hình ảnh.",
                )
        except Exception as exc:
            err_msg = str(exc).strip().splitlines()[0][:180]
            print(f"[WARN][ASR] Không tách được âm thanh ({err_msg}), tiếp tục bóc hình ảnh.")
            return TranscriptResult(
                asr_provider="audio-extract-error",
                warning=f"Không tách được âm thanh ({err_msg}). Đã bỏ qua ASR và tiếp tục bóc hình ảnh.",
            )

        try:
            client = Groq(api_key=resolved_key, timeout=45.0)
            with mp3_path.open("rb") as audio_file:
                resp = client.audio.transcriptions.create(
                    file=(mp3_path.name, audio_file.read()),
                    model="whisper-large-v3-turbo",
                    response_format="verbose_json",
                    timestamp_granularities=["word", "segment"],
                    temperature=0.0,
                )
        except Exception as exc:
            err_msg = str(exc).strip().splitlines()[0][:200]
            print(f"[WARN][ASR] Groq Whisper lỗi ({err_msg}), tiếp tục bóc hình ảnh.")
            return TranscriptResult(
                asr_provider="groq-error",
                warning=f"Groq ASR lỗi ({err_msg}). Đã bỏ qua lời thoại và tiếp tục bóc hình ảnh.",
            )

    raw_words = getattr(resp, "words", None) or (resp.get("words") if isinstance(resp, dict) else []) or []
    full_text = (getattr(resp, "text", None) or (resp.get("text") if isinstance(resp, dict) else "") or "").strip()
    language = getattr(resp, "language", None) or (resp.get("language") if isinstance(resp, dict) else "unknown") or "unknown"

    words: List[WordTimestamp] = []
    for item in raw_words:
        w_text = (item.get("word") if isinstance(item, dict) else getattr(item, "word", "")).strip()
        w_start = float(item.get("start") if isinstance(item, dict) else getattr(item, "start", 0.0))
        w_end = float(item.get("end") if isinstance(item, dict) else getattr(item, "end", w_start))
        if w_text:
            words.append(WordTimestamp(word=w_text, start=round(w_start, 2), end=round(w_end, 2)))

    total_words = len(words) if words else len(full_text.split())
    avg_wps = round(total_words / duration_sec, 2) if duration_sec > 0 else 0.0
    first_word_start = words[0].start if words else None

    hook_words = [w.word for w in words if w.start <= 3.5]
    hook_text = " ".join(hook_words).strip()
    if not hook_text and full_text:
        hook_text = " ".join(full_text.split()[:12])

    return TranscriptResult(
        full_text=full_text,
        language=str(language),
        words=words,
        total_words=total_words,
        avg_wps=avg_wps,
        pacing_label=classify_wps(avg_wps),
        hook_text=hook_text,
        hook_tag=suggest_hook_tag(hook_text),
        first_word_start=first_word_start,
    )


def slice_words_for_shot(
    words: List[WordTimestamp],
    start: float,
    end: float,
    is_last: bool = False,
) -> tuple[str, int, float]:
    """
    Assign words using an end-weighted anchor (0.3 * start + 0.7 * end) so J-cut
    pre-lap words at the start of Shot N+1 snap cleanly to Shot N+1.
    """
    matched = []
    for w in words:
        anchor = w.start * 0.3 + w.end * 0.7
        if is_last:
            if start <= anchor <= end + 0.25:
                matched.append(w.word)
        else:
            if start <= anchor < end:
                matched.append(w.word)

    count = len(matched)
    dur = max(0.05, end - start)
    wps = round(count / dur, 2) if count else 0.0
    return " ".join(matched).strip(), count, wps
