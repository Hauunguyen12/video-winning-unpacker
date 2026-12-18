#!/usr/bin/env python3
"""Local FastAPI Web UI Server for Video Winning Unpacker v2.3 (Chrome-first + Silent App + Shutdown)."""

from __future__ import annotations

import io
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import webbrowser
import zipfile
from pathlib import Path
from typing import List, Optional

BASE_DIR = Path(__file__).resolve().parent

# Safe logging when launched via pythonw.exe on Windows (stdout/stderr can be None) or --headless
if sys.stdout is None or sys.stderr is None or "--headless" in sys.argv:
    _log_file = (BASE_DIR / "server.log").open("a", encoding="utf-8", errors="replace", buffering=1)
    sys.stdout = _log_file
    sys.stderr = _log_file
else:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from unpacker import __version__ as APP_VERSION
from unpacker.benchmark import build_batch_benchmark
from unpacker.config import PROFILES
from unpacker.pipeline import unpack_video

WEB_DIR = BASE_DIR / "web"
UNPACKED_ROOT = BASE_DIR / "unpacked"
UNPACKED_ROOT.mkdir(parents=True, exist_ok=True)
UPLOAD_STAGING = BASE_DIR / "_uploads"
UPLOAD_STAGING.mkdir(parents=True, exist_ok=True)
BROWSER_PROFILE_DIR = BASE_DIR / ".browser_profile"
TAURI_WEBVIEW_DIR = (
    Path(os.environ.get("LOCALAPPDATA", "")) / "com.antigravity.video-winning-unpacker" / "EBWebView"
    if os.environ.get("LOCALAPPDATA")
    else Path("/nonexistent")
)

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

app = FastAPI(title=f"Video Winning Unpacker v{APP_VERSION}", version=APP_VERSION)
app.mount("/assets", StaticFiles(directory=str(UNPACKED_ROOT)), name="assets")


class FolderBatchRequest(BaseModel):
    folder_path: str
    mode: str = "balanced"
    threshold: Optional[float] = None
    force: bool = False
    skip_asr: bool = False
    skip_ocr: bool = False
    groq_api_key: Optional[str] = None


class BenchmarkRequest(BaseModel):
    slugs: Optional[List[str]] = None


class BatchExportRequest(BaseModel):
    slugs: List[str]
    pack: str = "ai"  # "ai" | "full"


class CacheClearRequest(BaseModel):
    scope: str = "uploads"  # "uploads" | "all" | "browser_cache"


class OpenFolderRequest(BaseModel):
    slug: Optional[str] = None


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def _fmt_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    if num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB"


def _get_storage_stats() -> dict:
    up_bytes = _dir_size_bytes(UPLOAD_STAGING)
    unp_bytes = _dir_size_bytes(UNPACKED_ROOT)
    prof_bytes = _dir_size_bytes(BROWSER_PROFILE_DIR) + _dir_size_bytes(TAURI_WEBVIEW_DIR)
    up_files = len([p for p in UPLOAD_STAGING.iterdir() if p.is_file()]) if UPLOAD_STAGING.exists() else 0
    unp_dirs = len([p for p in UNPACKED_ROOT.iterdir() if p.is_dir() and (p / "meta.json").exists()]) if UNPACKED_ROOT.exists() else 0
    return {
        "uploads_bytes": up_bytes,
        "uploads_human": _fmt_size(up_bytes),
        "uploads_count": up_files,
        "unpacked_bytes": unp_bytes,
        "unpacked_human": _fmt_size(unp_bytes),
        "unpacked_count": unp_dirs,
        "profile_bytes": prof_bytes,
        "profile_human": _fmt_size(prof_bytes),
        "total_bytes": up_bytes + unp_bytes + prof_bytes,
        "total_human": _fmt_size(up_bytes + unp_bytes + prof_bytes),
    }


def _safe_slug_dir(slug: str) -> Path:
    folder = (UNPACKED_ROOT / slug).resolve()
    if not folder.exists() or UNPACKED_ROOT.resolve() not in folder.parents:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy gói unpacked: {slug}")
    return folder


def _add_slug_to_zip(zf: zipfile.ZipFile, folder: Path, prefix: str, pack: str) -> None:
    """Add either ultra-light AI pack (md + contact sheets) or full pack (+ keyframes + meta.json)."""
    for item in sorted(folder.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(folder)
        if pack == "ai":
            if rel.name == "pack_for_ai.md" or rel.name.startswith("contact_sheet_"):
                zf.write(item, f"{prefix}/{rel.as_posix()}")
        else:
            zf.write(item, f"{prefix}/{rel.as_posix()}")


def _build_antigravity_prompt(slug: str, meta: dict) -> str:
    out_dir = (UNPACKED_ROOT / slug).resolve()
    assets = meta.get("assets", {})
    sheets = assets.get("contact_sheets", [])
    refs = [f"@{out_dir / 'pack_for_ai.md'}"]
    for s in sheets:
        refs.append(f"@{out_dir / s}")

    refs_line = " ".join(refs)
    return (
        f"{refs_line}\n\n"
        "Hãy phân tích video winning này theo chuẩn UGC / Omni / Seedance:\n"
        "1. Bóc tách cấu trúc Hook 0–3.5s (Visual Action + Spoken Hook + On-Screen Text OCR + SFX Spike).\n"
        "2. Đánh giá nhịp cắt (ASL), bố cục khung hình (Shot Scale / Hand Demo), Lighting DNA, chuyển động camera (LEGO Motion), năng lượng âm thanh và tốc độ thoại (WPS).\n"
        "3. Chỉ ra 3 yếu tố giữ chân mạnh nhất và các điểm yếu (nếu có STATIC_RISK / dead air).\n"
        "4. Đề xuất 1 kịch bản chuyển thể mới giữ nguyên khung nhịp winning này cho sản phẩm của tôi."
    )


def _list_unpacked_items() -> List[dict]:
    items = []
    if not UNPACKED_ROOT.exists():
        return items
    for folder in sorted(UNPACKED_ROOT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not folder.is_dir():
            continue
        meta_file = folder / "meta.json"
        if not meta_file.exists():
            continue
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            tel = meta.get("telemetry", {})
            tr = meta.get("transcript", {})
            sh = meta.get("shots_summary", {})
            items.append({
                "slug": folder.name,
                "filename": tel.get("filename", folder.name),
                "duration": tel.get("duration", 0),
                "video_type": tel.get("video_type", ""),
                "shots_count": sh.get("total_shots", 0),
                "asl": sh.get("average_shot_length", 0),
                "avg_wps": tr.get("avg_wps", 0),
                "pacing_label": tr.get("pacing_label", ""),
                "hook_tag": tr.get("hook_tag", ""),
                "profile": meta.get("profile", "balanced"),
                "unpacked_at": meta.get("unpacked_at", ""),
            })
        except Exception:
            continue
    return items


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = WEB_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Missing web/index.html")
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/icon.png")
def app_icon() -> FileResponse:
    icon_path = WEB_DIR / "icon.png"
    if not icon_path.exists():
        raise HTTPException(status_code=404, detail="Missing web/icon.png")
    return FileResponse(icon_path, media_type="image/png")


@app.get("/favicon.ico")
def app_favicon() -> FileResponse:
    ico_path = WEB_DIR / "icon.ico"
    if ico_path.exists():
        return FileResponse(ico_path, media_type="image/x-icon")
    icon_path = WEB_DIR / "icon.png"
    if icon_path.exists():
        return FileResponse(icon_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Missing icon")


@app.get("/api/config")
def get_config() -> dict:
    return {
        "version": APP_VERSION,
        "has_env_groq_key": bool((os.getenv("GROQ_API_KEY") or "").strip()),
        "unpacked_root": str(UNPACKED_ROOT.resolve()),
        "browser_profile": str(BROWSER_PROFILE_DIR.resolve()),
        "profiles": [
            {"id": p.name, "label": p.label, "threshold": p.scene_threshold}
            for p in PROFILES.values()
        ],
    }


@app.get("/api/storage")
def get_storage() -> dict:
    return _get_storage_stats()


@app.get("/api/library")
def get_library() -> dict:
    return {"items": _list_unpacked_items(), "storage": _get_storage_stats()}


@app.post("/api/shutdown")
def shutdown_server() -> dict:
    threading.Timer(0.35, lambda: os._exit(0)).start()
    return {"status": "shutting_down"}


@app.get("/api/item/{slug}")
def get_item(slug: str) -> dict:
    folder = _safe_slug_dir(slug)
    meta_path = folder / "meta.json"
    pack_path = folder / "pack_for_ai.md"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="Thiếu meta.json")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    pack_md = pack_path.read_text(encoding="utf-8") if pack_path.exists() else ""

    kf_dir = folder / "keyframes_start"
    keyframes = sorted([p.name for p in kf_dir.glob("*.jpg")]) if kf_dir.exists() else []
    sheets = meta.get("assets", {}).get("contact_sheets", [])

    return {
        "slug": slug,
        "output_dir": str(folder),
        "meta": meta,
        "pack_md": pack_md,
        "contact_sheet_urls": [f"/assets/{slug}/{name}" for name in sheets],
        "keyframe_urls": [
            {"name": name, "url": f"/assets/{slug}/keyframes_start/{name}"}
            for name in keyframes
        ],
        "ai_prompt": _build_antigravity_prompt(slug, meta),
    }


@app.delete("/api/item/{slug}")
def delete_item(slug: str) -> dict:
    folder = _safe_slug_dir(slug)
    shutil.rmtree(folder, ignore_errors=False)
    return {
        "deleted": slug,
        "library": _list_unpacked_items(),
        "storage": _get_storage_stats(),
    }


@app.get("/api/download/{slug}")
def download_single_zip(slug: str, pack: str = Query("full", pattern="^(full|ai)$")) -> StreamingResponse:
    folder = _safe_slug_dir(slug)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _add_slug_to_zip(zf, folder, prefix=slug, pack=pack)
    buf.seek(0)
    suffix = "ai_pack" if pack == "ai" else "full_pack"
    filename = f"{slug}_{suffix}.zip"
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/download/batch")
def download_batch_zip(req: BatchExportRequest) -> StreamingResponse:
    if not req.slugs:
        raise HTTPException(status_code=400, detail="Chưa chọn video nào để tải Batch.")
    pack = "ai" if req.pack == "ai" else "full"

    folders = [_safe_slug_dir(s) for s in req.slugs]
    md_path, _, _ = build_batch_benchmark(UNPACKED_ROOT, slugs=req.slugs)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if md_path.exists():
            zf.write(md_path, "batch_benchmark.md")
        for folder in folders:
            _add_slug_to_zip(zf, folder, prefix=folder.name, pack=pack)
    buf.seek(0)
    suffix = "ai_pack" if pack == "ai" else "full_pack"
    filename = f"batch_{len(folders)}videos_{suffix}.zip"
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/prompt/batch")
def build_batch_prompt(req: BenchmarkRequest) -> dict:
    slugs = req.slugs or [it["slug"] for it in _list_unpacked_items()]
    if not slugs:
        raise HTTPException(status_code=400, detail="Chưa có video nào để tạo Batch Prompt.")
    md_path, _, summary = build_batch_benchmark(UNPACKED_ROOT, slugs=slugs)

    refs = [f"@{md_path}"]
    for s in slugs:
        folder = _safe_slug_dir(s)
        pack_file = folder / "pack_for_ai.md"
        hook_img = folder / "contact_sheet_hook.jpg"
        if pack_file.exists():
            refs.append(f"@{pack_file}")
        if hook_img.exists():
            refs.append(f"@{hook_img}")

    prompt = (
        " ".join(refs)
        + f"\n\nHãy đối chiếu và rút ra công thức Winning DNA từ nhóm {summary['total_videos']} video trên:\n"
        "1. So sánh Hook 0–3.5s (Spoken Hook + Visual Text Hook OCR + SFX Spike) giữa các video để chọn ra 2 mẫu chặn lướt mạnh nhất.\n"
        "2. Chốt thông số khung xương chung: ASL trung vị, dải WPS (Hook vs Body), combo Camera Motion + Shot Scale (`HAND_DEMO` / `TALKING_HEAD`) thắng nhiều nhất.\n"
        "3. Thiết kế 1 kịch bản Shot-by-Shot mới tổng hợp những điểm mạnh nhất của cả nhóm video này."
    )
    return {"count": len(slugs), "prompt": prompt}


@app.post("/api/open-folder")
def open_folder(req: OpenFolderRequest) -> dict:
    target = _safe_slug_dir(req.slug) if req.slug else UNPACKED_ROOT.resolve()
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        return {"opened": str(target)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Không thể mở thư mục: {exc}")


@app.post("/api/cache/clear")
def clear_cache(req: CacheClearRequest) -> dict:
    scope = req.scope.strip().lower()
    freed_bytes = 0

    if scope in ("uploads", "all"):
        freed_bytes += _dir_size_bytes(UPLOAD_STAGING)
        if UPLOAD_STAGING.exists():
            for child in UPLOAD_STAGING.iterdir():
                if child.is_file():
                    child.unlink(missing_ok=True)
                elif child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)

    if scope == "all":
        freed_bytes += _dir_size_bytes(UNPACKED_ROOT)
        if UNPACKED_ROOT.exists():
            for child in UNPACKED_ROOT.iterdir():
                if child.is_file():
                    child.unlink(missing_ok=True)
                elif child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)

    if scope == "browser_cache":
        cache_targets = [
            TAURI_WEBVIEW_DIR / "Default" / "Cache",
            TAURI_WEBVIEW_DIR / "Default" / "Code Cache",
            TAURI_WEBVIEW_DIR / "Default" / "GPUCache",
            TAURI_WEBVIEW_DIR / "GrShaderCache",
            TAURI_WEBVIEW_DIR / "ShaderCache",
            TAURI_WEBVIEW_DIR / "GraphiteDawnCache",
            TAURI_WEBVIEW_DIR / "Crashpad",
            BROWSER_PROFILE_DIR,
        ]
        for t in cache_targets:
            if t.exists():
                freed_bytes += _dir_size_bytes(t)
                shutil.rmtree(t, ignore_errors=True)

    if scope not in ("uploads", "all", "browser_cache"):
        raise HTTPException(status_code=400, detail="scope phải là uploads, all, hoặc browser_cache")

    return {
        "scope": scope,
        "freed_bytes": freed_bytes,
        "freed_human": _fmt_size(freed_bytes),
        "library": _list_unpacked_items(),
        "storage": _get_storage_stats(),
    }


@app.post("/api/unpack/upload")
async def unpack_uploaded(
    files: List[UploadFile] = File(...),
    mode: str = Form("balanced"),
    threshold: Optional[str] = Form(None),
    force: bool = Form(False),
    skip_asr: bool = Form(False),
    skip_ocr: bool = Form(False),
    auto_clean_upload: bool = Form(True),
    groq_api_key: Optional[str] = Form(None),
) -> dict:
    parsed_thresh = float(threshold) if threshold and threshold.strip() else None
    results = []
    errors = []

    for up in files:
        if not up.filename:
            continue
        suffix = Path(up.filename).suffix.lower()
        if suffix not in VIDEO_EXTS:
            errors.append({"file": up.filename, "error": "Định dạng không hỗ trợ"})
            continue

        safe_name = Path(up.filename).name
        dest = UPLOAD_STAGING / safe_name
        with dest.open("wb") as buf:
            shutil.copyfileobj(up.file, buf)

        try:
            outcome = unpack_video(
                video_path=dest,
                output_root=UNPACKED_ROOT,
                mode=mode,
                threshold=parsed_thresh,
                force=force,
                groq_api_key=groq_api_key,
                skip_asr=skip_asr,
                skip_ocr=skip_ocr,
            )
            results.append({
                "slug": outcome.output_dir.name,
                "filename": safe_name,
                "cached": outcome.cached,
                "elapsed_sec": outcome.elapsed_sec,
                "shots_count": outcome.shots_count,
                "video_type": outcome.video_type,
                "hook_tag": outcome.hook_tag,
                "avg_wps": outcome.avg_wps,
            })
            if auto_clean_upload:
                dest.unlink(missing_ok=True)
        except Exception as exc:
            errors.append({"file": safe_name, "error": str(exc)})

    return {
        "results": results,
        "errors": errors,
        "library": _list_unpacked_items(),
        "storage": _get_storage_stats(),
    }


@app.post("/api/unpack/folder")
def unpack_folder(req: FolderBatchRequest) -> dict:
    raw = req.folder_path.strip().strip('"').strip("'")
    target = Path(raw)
    if not target.exists():
        raise HTTPException(status_code=400, detail=f"Đường dẫn không tồn tại: {raw}")

    if target.is_file():
        video_files = [target] if target.suffix.lower() in VIDEO_EXTS else []
    else:
        video_files = sorted(
            p for p in target.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS
        )

    if not video_files:
        raise HTTPException(status_code=400, detail="Không tìm thấy file video (.mp4/.mov/.mkv) trong đường dẫn.")

    results = []
    errors = []
    for vid in video_files:
        try:
            outcome = unpack_video(
                video_path=vid,
                output_root=UNPACKED_ROOT,
                mode=req.mode,
                threshold=req.threshold,
                force=req.force,
                groq_api_key=req.groq_api_key,
                skip_asr=req.skip_asr,
                skip_ocr=req.skip_ocr,
            )
            results.append({
                "slug": outcome.output_dir.name,
                "filename": vid.name,
                "cached": outcome.cached,
                "elapsed_sec": outcome.elapsed_sec,
                "shots_count": outcome.shots_count,
                "video_type": outcome.video_type,
                "hook_tag": outcome.hook_tag,
                "avg_wps": outcome.avg_wps,
            })
        except Exception as exc:
            errors.append({"file": vid.name, "error": str(exc)})

    return {
        "results": results,
        "errors": errors,
        "library": _list_unpacked_items(),
        "storage": _get_storage_stats(),
    }


@app.post("/api/benchmark")
def run_benchmark(req: BenchmarkRequest) -> dict:
    try:
        md_path, json_path, summary = build_batch_benchmark(UNPACKED_ROOT, slugs=req.slugs)
        md_text = md_path.read_text(encoding="utf-8")
        ai_prompt = (
            f"@{md_path}\n\n"
            "Dựa trên bảng tổng hợp Batch Benchmark Winning DNA này, hãy rút ra:\n"
            "1. Công thức khung xương chuẩn của ngách (ASL lý tưởng, dải WPS Hook vs Body, nhánh Hook thắng nhiều nhất).\n"
            "2. Bộ combo Camera Motion + Shot Scale (`HAND_DEMO` / `TALKING_HEAD` / `B-ROLL`) mang lại retention cao nhất.\n"
            "3. Checklist 5 nguyên tắc sản xuất video mới để đánh bại mức trung vị của batch này."
        )
        return {
            "md_path": str(md_path),
            "json_path": str(json_path),
            "summary": summary,
            "markdown": md_text,
            "ai_prompt": ai_prompt,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _find_chromium_binary() -> Optional[str]:
    override = (os.getenv("UNPACKER_BROWSER_BIN") or "").strip()
    if override and Path(override).exists():
        return override

    candidates: List[str] = []
    if sys.platform.startswith("win"):
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local_app = os.environ.get("LOCALAPPDATA", "")
        # Priority 1: Google Chrome
        candidates.extend([
            rf"{pf}\Google\Chrome\Application\chrome.exe",
            rf"{pf86}\Google\Chrome\Application\chrome.exe",
            rf"{local_app}\Google\Chrome\Application\chrome.exe",
        ])
        found_chrome = shutil.which("chrome")
        if found_chrome:
            candidates.append(found_chrome)
        # Fallback: Microsoft Edge
        candidates.extend([
            rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
            rf"{pf}\Microsoft\Edge\Application\msedge.exe",
        ])
        found_edge = shutil.which("msedge")
        if found_edge:
            candidates.append(found_edge)
    elif sys.platform == "darwin":
        candidates.extend([
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ])
    else:
        for cmd in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
            found = shutil.which(cmd)
            if found:
                candidates.append(found)

    for path in candidates:
        if path and Path(path).exists():
            return path
    return None


def _launch_app_window(url: str) -> None:
    use_default_tab = "--tab" in sys.argv or os.getenv("UNPACKER_BROWSER_MODE") == "tab"
    binary = None if use_default_tab else _find_chromium_binary()
    if binary:
        BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        cmd = [
            binary,
            f"--app={url}",
            f"--user-data-dir={BROWSER_PROFILE_DIR.resolve()}",
            "--window-size=1400,900",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-component-update",
            "--disk-cache-size=20971520",
            "--media-cache-size=10485760",
        ]
        try:
            kwargs: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
            if sys.platform.startswith("win"):
                kwargs["creationflags"] = (
                    getattr(subprocess, "DETACHED_PROCESS", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                )
            subprocess.Popen(cmd, **kwargs)
            print(f"[APP MODE] Đã mở cửa sổ độc lập ({Path(binary).name}) | Profile: {BROWSER_PROFILE_DIR}")
            return
        except Exception as exc:
            print(f"[APP MODE] Không mở được cửa sổ riêng ({exc}), chuyển sang trình duyệt mặc định.")

    webbrowser.open(url)


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def main() -> None:
    host = "127.0.0.1"
    port = int(os.getenv("UNPACKER_PORT", "8765"))
    url = f"http://{host}:{port}"

    headless = "--headless" in sys.argv or os.getenv("UNPACKER_HEADLESS") == "1"

    # Single-instance guard: if server is already up, just pop the app window (unless headless)
    if _is_port_open(host, port):
        print(f"[VIDEO WINNING UNPACKER v{APP_VERSION}] Server đã chạy sẵn tại {url}.")
        if not headless:
            _launch_app_window(url)
        return

    print(f"[VIDEO WINNING UNPACKER v{APP_VERSION}] Local Server đang chạy tại: {url} (headless={headless})")
    if not headless:
        threading.Timer(1.1, lambda: _launch_app_window(url)).start()
    uvicorn.run(app, host=host, port=port, log_config=None, access_log=False)


if __name__ == "__main__":
    main()
