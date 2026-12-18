# Video Winning Unpacker v2.0 (UGC / Omni / Seedance AI-Ready Asset Engine)

Công cụ chạy **100% local trên Windows** giúp nén mọi video winning `.mp4` (15s – 180s) thành gói tài nguyên chuẩn AI-Ready (`pack_for_ai.md` + `contact_sheet_*.jpg` + `keyframes_start/` + `meta.json`), giảm **85–90% token** khi đưa vào **Antigravity** hoặc **Google AI Studio**.

## Điểm mới ở bản v2.0
1. **On-Screen Text OCR (`unpacker/ocr.py`):** Tự đọc chữ chèn trên video (Visual Text Hook 0–3.5s & caption từng Shot) bằng `RapidOCR` ONNX CPU.
2. **Shot Scale, Hand-Demo & Lighting DNA (`unpacker/framing.py`):** Tự phân loại từng Shot (`TALKING_HEAD CU/MCU/WS`, `HAND_DEMO`, `PRODUCT / B-ROLL`) bằng MediaPipe (có OpenCV fallback) + đo ánh sáng/nhiệt độ màu (`Bright · Warm · High-Contrast`).
3. **Tầng 7 — Batch Benchmark Aggregator (`unpacker/benchmark.py`):** Quét toàn bộ `unpacked/*/meta.json` để xuất `batch_benchmark.md` tổng hợp DNA của cả ngách (ASL trung vị, WPS Hook vs Body, phân bố Hook N1–N6, top Camera Motion & Shot Scale).
4. **Logo Icon Premium (`web/icon.png`):** Tích hợp sẵn favicon & brand icon bo tròn cắt nền đồng bộ `info_frontend_ui_ux.md`.

## Cách cập nhật đè từ v1 lên v2
1. Giải nén đè toàn bộ file vào thư mục `video-winning-unpacker` hiện tại (giữ nguyên file `.env` và thư mục `unpacked/` của bạn).
2. Cài bổ sung thư viện mới trong `.venv`:
   ```bash
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Chạy `run_ui.bat` (hoặc `python app.py`).

## Lệnh CLI v2.0
```bash
# Bóc batch + tự động xuất Batch Benchmark DNA cuối phiên
python video_unpacker.py "C:\Chorme Download\*.mp4" --mode balanced --benchmark

# Chỉ tổng hợp Batch Benchmark từ các video đã bóc sẵn
python video_unpacker.py --benchmark

# Chạy nhanh không OCR / không ASR
python video_unpacker.py "video.mp4" --no-ocr --no-asr
```
