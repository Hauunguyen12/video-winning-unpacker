# Bug Report: Kiểm tra `import sys`, `server.log` & tiến trình cổng `8765`

## 1. Kiểm tra `sys.` và `import sys` trên toàn bộ file `.py`
- `app.py`: `has_import_sys=True`, `sys_uses=10` (L37, L39, L40, L41, L42, L361, L363, L561, L576, L594)
- `video_unpacker.py`: `has_import_sys=True`, `sys_uses=3` (L112, L137, L151)
- `unpacker/telemetry.py`: `has_import_sys=True`, `sys_uses=3` (L110, L147, L202)
- `unpacker/transcription.py`: `has_import_sys=True`, `sys_uses=1` (L57)
- Các file còn lại trong `unpacker/` (`__init__.py`, `benchmark.py`, `config.py`, `frames.py`, `framing.py`, `motion.py`, `ocr.py`, `packager.py`, `pipeline.py`, `shots.py`): `sys_uses=0`

=> Không có file nào thiếu `import sys`.

## 2. 60 dòng cuối `server.log` & kết quả chạy thử bóc 1 video
- **60 dòng cuối `server.log`:**
```text
[VIDEO WINNING UNPACKER v2.2] Local Server đang chạy tại: http://127.0.0.1:8765
[APP MODE] Đã mở cửa sổ Chromium độc lập (msedge.exe) | Profile tối giản: C:\Antigravity\frame\video-winning-unpacker\.browser_profile
Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)
...
ConnectionResetError: [WinError 10054] An existing connection was forcibly closed by the remote host
```
- **Chạy thử `video_unpacker.py` (`smoke_test_6s.mp4 --mode balanced --force --no-asr`):**
```text
[UNPACKER v2.0] Tìm thấy 1 video | mode=balanced | output=unpacked
  [1/1] smoke_test_6s.mp4 -> 4.88s | GROW (<60s) | 1 shots | 0.00 wps | [ASMR / Visual-Only Hook]
       -> C:\Antigravity\frame\video-winning-unpacker\unpacked\smoke_test_6s
[DONE] Hoàn tất 1/1 video.
```
=> Không phát sinh traceback `name 'sys' is not defined` trên code hiện tại.

## 3. Tiến trình `python.exe` / `pythonw.exe` & cổng `8765`
- **Cổng `8765` (`netstat -ano | findstr 8765`):**
  - `TCP 127.0.0.1:8765 LISTENING PID=428`
- **Tiến trình Python đang chạy (`Get-Process python, pythonw`):**
  - `PID=428` (`pythonw`, StartTime: `12/12/2026 12:05:48 PM`)
  - `PID=20040` (`pythonw`, StartTime: `12/12/2026 12:05:48 PM`)

**Nhận định:** Tiến trình `pythonw.exe` (`PID=428`) giữ cổng `8765` được khởi chạy từ `12:05:48 PM` (trước thời điểm sửa `import sys`), nên vẫn đang nạp code cũ trong RAM.
