# Video Winning Unpacker v2.4

Công cụ chạy **100% local trên Windows** giúp phân rã video short-form (`.mp4`, `.mov`, `.mkv`, `.webm`, `.m4v`) thành gói tài nguyên chuẩn **AI-Ready** (`pack_for_ai.md` + `contact_sheet_*.jpg` + `keyframes_start/` + `meta.json`), giảm **85–90% token** khi đưa cho AI Agent (Antigravity, Claude, Gemini, AI Studio) phân tích cấu trúc winning, hook, nhịp dựng, thoại và chữ trên màn hình.

Đi kèm **Desktop App Tauri v2 (Frameless)**, **Local FastAPI Web UI** (`http://127.0.0.1:8765`), và **CLI** để xử lý hàng loạt.

---

## Tính năng chính

- **Tauri v2 Frameless Desktop App (`src-tauri/`):** Giao diện desktop độc lập (WebView2), tự động bật/tắt Python backend ngầm trên cổng `8765`, kéo cửa sổ trực tiếp bằng thanh topbar.
- **Layer 1 — Telemetry & Audio Energy (`unpacker/telemetry.py`):** Đo thời lượng, FPS, độ phân giải, loudness (`dBFS`), phát hiện khoảng lặng ASMR và các điểm bùng nổ SFX/năng lượng âm thanh qua `ffprobe`/`ffmpeg`.
- **Layer 2 — Speech-to-Text (`unpacker/transcription.py`):** Bóc lời thoại & tốc độ nói (`WPS`) qua Groq Whisper API (`GROQ_API_KEY`), tự chống dính từ J-cut ở ranh giới shot. Nếu mất mạng, thiếu key hoặc lỗi API (401/429), pipeline tự bỏ qua ASR để tiếp tục bóc hình ảnh không crash.
- **Layer 3 — Shot Detection (`unpacker/shots.py`):** Tự động cắt cảnh bằng `PySceneDetect` (`ContentDetector`, tùy chỉnh `--threshold`).
- **Layer 4 — Sharpness Keyframes & Contact Sheets (`unpacker/frames.py`):** Chọn frame nét nhất trong cửa sổ lấy mẫu, xuất `keyframes_start/`, `contact_sheet_hook.jpg` (5s đầu) và `contact_sheet_body_*.jpg`.
- **Layer 5 — Camera Motion, Framing & OCR (`unpacker/motion.py`, `unpacker/framing.py`, `unpacker/ocr.py`):**
  - Đo chuyển động máy quay bằng Optical Flow (`PUSH-IN`, `PULL-BACK`, `PAN`, `TILT`, `HANDHELD ARC SWAY`, `STATIC`).
  - Phân loại Shot Scale (`TALKING_HEAD CU/MCU/WS`, `HAND_DEMO`, `PRODUCT / B-ROLL`) và ánh sáng/nhiệt độ màu bằng MediaPipe + OpenCV fallback.
  - Đọc chữ trên màn hình (On-Screen Text Hook 0–3.5s & caption từng shot) bằng `RapidOCR` ONNX CPU.
- **Layer 6 & 7 — AI Packager & Batch Benchmark (`unpacker/packager.py`, `unpacker/benchmark.py`):** Xuất `pack_for_ai.md` + `meta.json` cho từng video và tổng hợp `batch_benchmark.md` (DNA toàn bộ thư viện: ASL trung vị, WPS Hook vs Body, phân bố Hook, top Camera Motion & Shot Scale).

---

## Yêu cầu hệ thống

- **OS:** Windows 10/11 (khuyến nghị)
- **Python:** 3.10+
- **FFmpeg & FFprobe:** Có sẵn trong `PATH` (kiểm tra bằng `ffmpeg -version` và `ffprobe -version`)
- **Groq API Key (tùy chọn):** Lấy miễn phí tại [console.groq.com/keys](https://console.groq.com/keys) để bật bóc lời thoại ASR (có thể chạy offline 100% với `--no-asr` nếu không dùng key)
- **Rust + Visual Studio Build Tools (chỉ cần nếu tự build file `.exe` Tauri):** Cargo + MSVC linker (`link.exe`)

---

## Cài đặt nhanh (Quick Start)

### 1. Clone repo & tạo môi trường Python
```powershell
git clone https://github.com/Hauunguyen12/video-winning-unpacker.git
cd video-winning-unpacker

python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường (`.env`)
Copy file mẫu `.env.example` thành `.env` và điền `GROQ_API_KEY` của bạn:
```powershell
Copy-Item .env.example .env
```
Nội dung `.env`:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
UNPACKER_PORT=8765
```

---

## Hướng dẫn sử dụng

### Cách 1: Chạy Web UI / App Server bằng Python
```powershell
# Khởi chạy server tại http://127.0.0.1:8765 và tự mở giao diện trình duyệt
.\.venv\Scripts\python.exe app.py
```
Hoặc chạy file batch trên Windows:
```powershell
run_ui.bat
```

### Cách 2: Build & chạy Desktop App Tauri v2 (Frameless)
Nếu máy đã cài Rust (`cargo`) và Visual Studio C++ Build Tools:
```powershell
cd src-tauri
cargo build --release
Copy-Item target\release\video-winning-unpacker.exe "..\Video Winning Unpacker.exe"
cd ..
```
Sau đó mở `Video Winning Unpacker.exe` (hoặc chạy `cscript //nologo create_desktop_shortcut.vbs` để tạo shortcut ngoài Desktop).

### Cách 3: Chạy bằng CLI (`video_unpacker.py`)
```powershell
# Bóc 1 video với profile mặc định (balanced)
.\.venv\Scripts\python.exe video_unpacker.py "path\to\video.mp4" --mode balanced

# Bóc hàng loạt cả thư mục + xuất bảng tổng hợp DNA (batch_benchmark.md)
.\.venv\Scripts\python.exe video_unpacker.py "C:\Downloads\*.mp4" --mode balanced --benchmark

# Chạy offline 100% (không gọi Groq ASR) và tắt OCR để quét siêu nhanh
.\.venv\Scripts\python.exe video_unpacker.py "video.mp4" --mode fast --no-asr --no-ocr

# Chỉ tổng hợp Batch Benchmark từ các video đã bóc trong ./unpacked
.\.venv\Scripts\python.exe video_unpacker.py --benchmark

# Bỏ qua cache SHA256 và bóc lại từ đầu
.\.venv\Scripts\python.exe video_unpacker.py "video.mp4" --force
```

**Các tùy chọn CLI chính:**
- `--mode`: `balanced` (mặc định), `ultra` (chi tiết cao, ngưỡng cắt scene nhạy hơn `22.0`), `fast` (quét nhanh hàng loạt).
- `--output`: Thư mục lưu kết quả (mặc định: `unpacked`).
- `--threshold`: Ngưỡng `PySceneDetect ContentDetector` (mặc định `27.0` ở `balanced`, `22.0` ở `ultra`).
- `--force`: Bỏ qua cache SHA256 và bóc lại từ đầu.
- `--no-asr`: Tắt Groq Whisper (chạy hoàn toàn offline).
- `--no-ocr`: Tắt RapidOCR.
- `--benchmark`: Xuất `batch_benchmark.md` và `batch_benchmark.json`.

---

## Cấu trúc đầu ra & Cách dùng cho AI Agent

Mỗi video sau khi bóc sẽ nằm tại `unpacked/<video_slug>/`:
```text
unpacked/
├── batch_benchmark.md          # (Nếu chạy --benchmark) Tổng hợp DNA toàn bộ thư viện
├── batch_benchmark.json
└── <video_slug>/
    ├── pack_for_ai.md          # Bản tóm tắt tối ưu token + bảng SHOT-BY-SHOT TIMELINE
    ├── meta.json               # Dữ liệu JSON có cấu trúc cho automation / script
    ├── contact_sheet_hook.jpg  # Lưới ảnh 5 giây đầu (Hook)
    ├── contact_sheet_body_01.jpg
    └── keyframes_start/        # Frame mở đầu nét nhất của từng shot (S01_*.jpg, S02_*.jpg...)
```

**Quy trình gợi ý cho AI Agent khi phân tích video:**
1. Đọc `unpacked/<video_slug>/pack_for_ai.md` trước để nắm toàn bộ timeline, lời thoại, OCR, nhịp cắt (`ASL`), tốc độ nói (`WPS`) và chuyển động máy quay.
2. Chỉ mở xem `contact_sheet_hook.jpg` / `contact_sheet_body_*.jpg` (hoặc `keyframes_start/S*.jpg`) cho các shot cần kiểm tra bố cục hình ảnh chi tiết.
3. Đọc `unpacked/batch_benchmark.md` khi cần so sánh pattern winning giữa nhiều video cùng ngách.

---

## Cấu trúc mã nguồn

```text
video-winning-unpacker/
├── app.py                      # Local FastAPI server & REST API (cổng 8765)
├── video_unpacker.py           # CLI entry point (single / batch / benchmark)
├── unpacker/                   # Core 7-layer extraction engine
│   ├── config.py               # Profiles (balanced / ultra / fast) & heuristics
│   ├── telemetry.py            # ffprobe metadata & audio energy/SFX detection
│   ├── transcription.py        # Groq Whisper ASR + fallback + J-cut guard
│   ├── shots.py                # PySceneDetect shot segmentation
│   ├── frames.py               # Sharpness sampling, keyframes & contact sheets
│   ├── motion.py               # Optical Flow camera motion classifier
│   ├── framing.py              # Shot scale & lighting DNA (MediaPipe/OpenCV)
│   ├── ocr.py                  # On-screen text extraction (RapidOCR ONNX)
│   ├── packager.py             # Markdown & JSON output generator
│   ├── benchmark.py            # Cross-video batch DNA aggregator
│   └── pipeline.py             # Main orchestration & SHA256 cache
├── web/                        # Frontend UI (index.html + icons)
├── src-tauri/                  # Tauri v2 Frameless desktop wrapper (Rust)
├── .env.example                # Mẫu biến môi trường (không commit .env thật)
├── requirements.txt            # Python dependencies
├── run_ui.bat                  # Script khởi chạy nhanh trên Windows
└── create_desktop_shortcut.vbs # Tạo shortcut Desktop cho Windows
```
