"""Upgrade #5 (Layer 7) — Cross-Video Batch Benchmark Aggregator (Winning DNA Report)."""

from __future__ import annotations

import json
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def _safe_median(values: List[float]) -> float:
    return round(float(statistics.median(values)), 2) if values else 0.0


def _safe_mean(values: List[float]) -> float:
    return round(float(statistics.mean(values)), 2) if values else 0.0


def build_batch_benchmark(
    unpacked_root: Path,
    slugs: Optional[List[str]] = None,
) -> Tuple[Path, Path, dict]:
    """
    Scan unpacked/*/meta.json and synthesize:
      - unpacked/batch_benchmark.md (AI-ready cross-video Winning DNA)
      - unpacked/batch_benchmark.json
    """
    unpacked_root = Path(unpacked_root).resolve()
    metas: List[Tuple[str, dict]] = []

    if unpacked_root.exists():
        for folder in sorted(unpacked_root.iterdir()):
            if not folder.is_dir():
                continue
            if slugs and folder.name not in slugs:
                continue
            meta_file = folder / "meta.json"
            if not meta_file.exists():
                continue
            try:
                metas.append((folder.name, json.loads(meta_file.read_text(encoding="utf-8"))))
            except Exception:
                continue

    if not metas:
        raise ValueError(f"Chưa có dữ liệu unpacked/*/meta.json trong {unpacked_root} để tổng hợp Benchmark.")

    durations: List[float] = []
    asls: List[float] = []
    wpss: List[float] = []
    hook_wpss: List[float] = []
    body_wpss: List[float] = []
    first_words: List[float] = []
    dead_air_count = 0
    static_risk_videos = 0

    type_counter: Counter[str] = Counter()
    hook_counter: Counter[str] = Counter()
    motion_counter: Counter[str] = Counter()
    scale_counter: Counter[str] = Counter()
    lighting_counter: Counter[str] = Counter()

    rows: List[dict] = []

    for slug, m in metas:
        tel = m.get("telemetry", {})
        tr = m.get("transcript", {})
        sh_sum = m.get("shots_summary", {})
        shots = m.get("shots", [])

        dur = float(tel.get("duration") or 0.0)
        asl = float(sh_sum.get("average_shot_length") or 0.0)
        wps = float(tr.get("avg_wps") or 0.0)
        vtype = tel.get("video_type") or "UNKNOWN"
        htag = tr.get("hook_tag") or "[Unclassified Hook]"

        durations.append(dur)
        if asl > 0:
            asls.append(asl)
        if wps > 0:
            wpss.append(wps)

        fw = tel.get("first_word_delay")
        if fw is not None:
            first_words.append(float(fw))
        if tel.get("first_word_warning"):
            dead_air_count += 1
        if sh_sum.get("static_risk_shots"):
            static_risk_videos += 1

        type_counter[vtype] += 1
        hook_counter[htag] += 1

        for s in shots:
            cm = s.get("camera_motion") or "UNKNOWN"
            if not cm.startswith("FAST-SCAN"):
                motion_counter[cm] += 1
            sc = s.get("shot_scale")
            if sc and sc != "UNKNOWN":
                scale_counter[sc] += 1
            lt = s.get("lighting_dna")
            if lt and lt != "—":
                lighting_counter[lt] += 1

            swps = float(s.get("wps") or 0.0)
            if swps > 0:
                if float(s.get("start") or 0.0) < 5.0:
                    hook_wpss.append(swps)
                else:
                    body_wpss.append(swps)

        rows.append({
            "slug": slug,
            "filename": tel.get("filename", slug),
            "duration": dur,
            "video_type": vtype,
            "shots": sh_sum.get("total_shots", len(shots)),
            "asl": asl,
            "avg_wps": wps,
            "hook_tag": htag,
            "visual_hook_ocr": m.get("visual_hook_ocr", ""),
            "static_risk_count": len(sh_sum.get("static_risk_shots") or []),
        })

    n = len(metas)
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_videos": n,
        "video_types": dict(type_counter),
        "median_duration_sec": _safe_median(durations),
        "mean_duration_sec": _safe_mean(durations),
        "median_asl_sec": _safe_median(asls),
        "median_wps": _safe_median(wpss),
        "median_hook_wps": _safe_median(hook_wpss),
        "median_body_wps": _safe_median(body_wpss),
        "median_first_word_sec": _safe_median(first_words),
        "dead_air_rate_pct": round((dead_air_count / n) * 100.0, 1),
        "static_risk_rate_pct": round((static_risk_videos / n) * 100.0, 1),
        "hook_vault_distribution": dict(hook_counter.most_common()),
        "top_camera_motions": dict(motion_counter.most_common(6)),
        "top_shot_scales": dict(scale_counter.most_common(6)),
        "top_lighting_dna": dict(lighting_counter.most_common(5)),
        "videos": rows,
    }

    # Build Markdown report optimized for Google AI Studio / Antigravity
    lines: List[str] = [
        f"# BATCH WINNING DNA BENCHMARK ({n} VIDEOS)",
        "",
        f"- **Generated:** {summary['generated_at']}",
        f"- **Mix:** " + " · ".join(f"{k}: {v} ({round(v / n * 100)}%)" for k, v in type_counter.items()),
        f"- **Median Duration:** {summary['median_duration_sec']}s (Avg {summary['mean_duration_sec']}s) | **Median ASL:** {summary['median_asl_sec']}s/shot",
        f"- **Pacing Curve (Median WPS):** Overall `{summary['median_wps']} wps` | Hook (0–5s) `{summary['median_hook_wps']} wps` | Body `{summary['median_body_wps']} wps`",
        f"- **First-Word Delay (Median):** {summary['median_first_word_sec']}s | **Dead-Air Rate (>0.5s):** {summary['dead_air_rate_pct']}% | **Static-Risk Rate (>6s):** {summary['static_risk_rate_pct']}%",
        "",
        "## HOOK VAULT DISTRIBUTION",
        "",
        "| Hook Branch | Videos | Share |",
        "| :--- | :--- | :--- |",
    ]
    for tag, cnt in hook_counter.most_common():
        lines.append(f"| `{tag}` | {cnt} | {round(cnt / n * 100, 1)}% |")

    total_motion_shots = sum(motion_counter.values()) or 1
    lines.extend([
        "",
        "## TOP CAMERA MOTIONS (LEGO MOTION DNA)",
        "",
        "| Camera Motion | Shots | Share |",
        "| :--- | :--- | :--- |",
    ])
    for mot, cnt in motion_counter.most_common(6):
        lines.append(f"| `{mot}` | {cnt} | {round(cnt / total_motion_shots * 100, 1)}% |")

    total_scale_shots = sum(scale_counter.values()) or 1
    lines.extend([
        "",
        "## TOP SHOT SCALES & SUBJECTS (FRAMING DNA)",
        "",
        "| Shot Scale / Subject | Shots | Share |",
        "| :--- | :--- | :--- |",
    ])
    for sc, cnt in scale_counter.most_common(6):
        lines.append(f"| `{sc}` | {cnt} | {round(cnt / total_scale_shots * 100, 1)}% |")

    lines.extend([
        "",
        "## VIDEO-BY-VIDEO COMPARISON",
        "",
        "| Video | Type | Dur | Shots | ASL | WPS | Hook Tag | Visual Hook OCR |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for r in rows:
        ocr_str = (r["visual_hook_ocr"] or "—").replace("|", "\\|")
        if len(ocr_str) > 60:
            ocr_str = ocr_str[:59] + "…"
        lines.append(
            f"| `{r['filename']}` | {r['video_type']} | {r['duration']}s | {r['shots']} | {r['asl']}s | {r['avg_wps']} | `{r['hook_tag']}` | {ocr_str} |"
        )

    lines.append("")
    md_path = unpacked_root / "batch_benchmark.md"
    json_path = unpacked_root / "batch_benchmark.json"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    return md_path, json_path, summary
