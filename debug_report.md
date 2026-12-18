# Debug Report: Desktop Shortcut (`Video Winning Unpacker.lnk`)

## 1. Thông tin Shortcut (`Desktop\Video Winning Unpacker.lnk`)
- **TargetPath:** `C:\Antigravity\frame\video-winning-unpacker\run_ui.bat`
- **WorkingDirectory:** `C:\Antigravity\frame\video-winning-unpacker`

## 2. Nội dung `run_ui.bat` và `app.py` (`_launch_app_window`, `main`)

### `run_ui.bat`
```bat
@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Video Winning Unpacker v2.1 — Local Engine
echo ============================================================
echo   VIDEO WINNING UNPACKER v2.1 — Isolated Chromium App Mode
echo ============================================================
if not exist ".venv" (
    echo [1/2] Dang tao moi truong ao Python (.venv)...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    echo [2/2] Dang cai dat thu vien tu requirements.txt...
    pip install --upgrade pip
    pip install -r requirements.txt
) else (
    call .venv\Scripts\activate.bat
)

if not exist ".env" (
    copy .env.example .env >nul
    echo [LUU Y] Da tao file .env tu .env.example. Hay dien GROQ_API_KEY (hoac nhap tren Web UI).
)

echo [INFO] Tu dong mo cua so Chromium doc lap (Profile rieng: .browser_profile\)
echo [INFO] Dong cua so nay de tat server local.
python -u app.py
pause
```

### `app.py` (`_launch_app_window` & `main`)
```python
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
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"[APP MODE] Đã mở cửa sổ Chromium độc lập ({Path(binary).name}) | Profile tối giản: {BROWSER_PROFILE_DIR}")
            return
        except Exception as exc:
            print(f"[APP MODE] Không mở được cửa sổ riêng ({exc}), chuyển sang trình duyệt mặc định.")

    webbrowser.open(url)


def main() -> None:
    import socket

    host = "127.0.0.1"
    port = int(os.getenv("UNPACKER_PORT", "8765"))
    url = f"http://{host}:{port}"

    try:
        with socket.create_connection((host, port), timeout=0.4):
            print(f"[VIDEO WINNING UNPACKER v2.2] Server đã chạy sẵn tại {url} — mở cửa sổ app...")
            _launch_app_window(url)
            return
    except OSError:
        pass

    print(f"[VIDEO WINNING UNPACKER v2.2] Local Server đang chạy tại: {url}")
    threading.Timer(1.1, lambda: _launch_app_window(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")
```

## 3. Kiểm tra cổng `8765` & tiến trình `.browser_profile`
- `netstat -ano | findstr 8765`: Không có output (cổng `8765` đang trống).
- Tiến trình `msedge.exe` / `chrome.exe` dùng `.browser_profile`: Không có tiến trình nào đang chạy.

## 4. Kết quả chạy trực tiếp `cmd /c run_ui.bat` (chờ 3 giây)
- **Trạng thái:** Đã thoát (nháy tắt ngay) với `EXIT=` (rỗng / crash cú pháp batch).
- **Output thực tế:**
```text
============================================================
'65001' is not recognized as an internal or external command,
operable program or batch file.
'd' is not recognized as an internal or external command,
operable program or batch file.
'e' is not recognized as an internal or external command,
operable program or batch file.
'ho' is not recognized as an internal or external command,
operable program or batch file.
'ho' is not recognized as an internal or external command,
operable program or batch file.
... was unexpected at this time.
```
- **Nguyên nhân phát hiện:** `run_ui.bat` có lỗi line-ending (LF thay vì CRLF) khiến `cmd.exe` đọc lệch byte đầu dòng sau `chcp 65001` (`chcp 65001` -> `65001`, `cd /d` -> `d`, `echo` -> `ho`) và thoát ngay lập tức.
