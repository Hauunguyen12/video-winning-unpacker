#!/usr/bin/env python3
"""CLI entry point for Video Winning Unpacker (Batch / Single / Folder / Benchmark)."""

from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path
from typing import List

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from unpacker import __version__ as APP_VERSION
from unpacker.benchmark import build_batch_benchmark
from unpacker.config import PROFILES
from unpacker.pipeline import unpack_video

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def resolve_inputs(raw_inputs: List[str]) -> List[Path]:
    files: List[Path] = []
    seen = set()
    for item in raw_inputs:
        p = Path(item)
        if p.is_dir():
            candidates = sorted(
                f for f in p.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXTS
            )
        elif any(ch in item for ch in ("*", "?", "[")):
            candidates = sorted(Path(m) for m in glob.glob(item))
        else:
            candidates = [p]

        for c in candidates:
            if c.is_file() and c.suffix.lower() in VIDEO_EXTS:
                res = c.resolve()
                if res not in seen:
                    seen.add(res)
                    files.append(res)
    return files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video_unpacker.py",
        description=f"Video Winning Unpacker v{APP_VERSION} — Biến video .mp4 thành gói AI-Ready + OCR + Framing + Batch Benchmark.",
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        help='Đường dẫn file .mp4, thư mục, hoặc glob pattern (VD: "C:\\Chorme Download\\*.mp4")',
    )
    parser.add_argument(
        "--mode",
        choices=list(PROFILES.keys()),
        default="balanced",
        help="Profile trích xuất: balanced (mặc định), ultra, fast",
    )
    parser.add_argument(
        "--output",
        default="unpacked",
        help="Thư mục gốc lưu kết quả (mặc định: ./unpacked)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Ngưỡng PySceneDetect ContentDetector (mặc định 27.0, cắt gắt dùng 22.0)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bỏ qua cache SHA256 và bóc lại từ đầu",
    )
    parser.add_argument(
        "--no-asr",
        action="store_true",
        help="Bỏ qua Groq Whisper (chạy offline 100%, chỉ trích visual + motion + telemetry)",
    )
    parser.add_argument(
        "--no-ocr",
        action="store_true",
        help="Bỏ qua On-Screen Text OCR (RapidOCR)",
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Xuất file batch_benchmark.md & batch_benchmark.json tổng hợp DNA từ toàn bộ thư mục --output",
    )
    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.inputs and not args.benchmark:
        parser.print_help()
        return 1

    ok = 0
    total = 0
    if args.inputs:
        videos = resolve_inputs(args.inputs)
        if not videos:
            print("[ERROR] Không tìm thấy file video (.mp4/.mov/.mkv/.webm) nào khớp đầu vào.", file=sys.stderr)
            return 1

        total = len(videos)
        print(f"[UNPACKER v{APP_VERSION}] Tìm thấy {total} video | mode={args.mode} | output={args.output}")
        for idx, vid in enumerate(videos, start=1):
            try:
                outcome = unpack_video(
                    video_path=vid,
                    output_root=Path(args.output),
                    mode=args.mode,
                    threshold=args.threshold,
                    force=args.force,
                    skip_asr=args.no_asr,
                    skip_ocr=args.no_ocr,
                )
                status = "CACHED" if outcome.cached else f"{outcome.elapsed_sec:.2f}s"
                print(
                    f"  [{idx}/{total}] {vid.name} -> {status} | "
                    f"{outcome.video_type} | {outcome.shots_count} shots | "
                    f"{outcome.avg_wps:.2f} wps | {outcome.hook_tag}"
                )
                print(f"       -> {outcome.output_dir}")
                ok += 1
            except Exception as exc:
                print(f"  [{idx}/{total}] [FAIL] {vid.name}: {exc}", file=sys.stderr)

        print(f"[DONE] Hoàn tất {ok}/{total} video.")

    if args.benchmark:
        try:
            md_path, json_path, summary = build_batch_benchmark(Path(args.output))
            print(
                f"[BENCHMARK] Đã tổng hợp {summary['total_videos']} video | "
                f"Median ASL: {summary['median_asl_sec']}s | Median WPS: {summary['median_wps']}"
            )
            print(f"       -> {md_path}")
            print(f"       -> {json_path}")
        except Exception as exc:
            print(f"[BENCHMARK FAIL] {exc}", file=sys.stderr)
            return 2

    return 0 if ok == total else 2


if __name__ == "__main__":
    raise SystemExit(main())
