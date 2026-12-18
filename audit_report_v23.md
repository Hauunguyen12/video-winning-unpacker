# Báo cáo Kiểm toán Kỹ thuật Toàn diện — Video Winning Unpacker v2.3

**Ngày kiểm toán:** 2026-12-12  
**Phạm vi:** `C:\Antigravity\frame\video-winning-unpacker` (v2.3)  
**Trạng thái:** Chỉ kiểm tra & ghi nhận bằng chứng thực tế, không chỉnh sửa mã nguồn.

---

## 1. Tóm tắt 6 Hạng mục Kiểm tra

| Hạng mục | Kết quả | Ghi chú bằng chứng thực tế |
| :--- | :---: | :--- |
| **1. Tĩnh & Môi trường** | **Đạt (có cảnh báo)** | 14/14 file `.py` qua `py_compile`. `cv2 5.1.0`, `scenedetect 0.7.4`, `rapidocr_onnxruntime`, `fastapi 0.168.0`, `uvicorn 0.56.0`, `groq 1.7.0`, `numpy 2.5.5`, `PIL 13.0.0`, `ffmpeg/ffprobe 9.0.1` đều có mặt. Phát hiện `telemetry.py` thiếu `encoding="utf-8"` khi gọi `subprocess.run(..., text=True)`. |
| **2. Desktop App & Tiến trình** | **Đạt** | `run_ui.bat` chuẩn CRLF + ASCII (`LF-only=False, non-ASCII=0`). Shortcut Desktop trỏ đúng `.venv\Scripts\pythonw.exe app.py`. `server.log` xác nhận chạy `v2.3` tại `http://127.0.0.1:8765` và mở bằng `chrome.exe`. |
| **3. Chạy thử End-to-End** | **Lỗi (Groq 401)** | Chạy `video_unpacker.py "_uploads\DfqcXK3PI8v.mp4" --mode balanced --force` thất bại ở Layer 2 với `401 Invalid API Key`. Pipeline dừng toàn bộ thay vì fallback sang chế độ không thoại. |
| **4. API & Frontend** | **Đạt** | Toàn bộ 15 lời gọi `/api/*` trong `web/index.html` khớp hoàn toàn với các route trong `app.py`. |
| **5. Edge Cases Phổ quát** | **Cần gia cố** | Video không có track audio (`ffmpeg` exit != 0) hoặc mất mạng/sai key Groq sẽ làm crash cả pipeline thay vì bỏ qua Layer 2. |
| **6. Tài liệu & Timeline** | **Hoàn tất** | Không thể trích `SHOT-BY-SHOT TIMELINE` của `DfqcXK3PI8v` do `unpacked\DfqcXK3PI8v\pack_for_ai.md` không tồn tại sau lần chạy lỗi 401. |

---

## 2. Bảng Phân loại Lỗi (P0 / P1 / P2)

### Mức P0 — Crash / Chặn luồng chính
| Mã | File + Dòng code | Triệu chứng / Bằng chứng log | Nguyên nhân gốc | Đề xuất hướng fix phổ quát |
| :--- | :--- | :--- | :--- | :--- |
| **P0-1** | `unpacker/transcription.py:59` & `unpacker/pipeline.py` | Chạy E2E video có API key lỗi/hết hạn hoặc mất mạng gây crash toàn bộ video: `[FAIL] DfqcXK3PI8v.mp4: Error code: 401 - invalid_api_key`. Tương tự nếu video không có track audio, `subprocess.run(cmd, check=True)` ném `CalledProcessError`. | Layer 2 (Groq ASR) không bọc `try/except` để fallback về danh sách thoại rỗng `[]` khi gặp lỗi mạng, lỗi auth (401/429) hoặc video câm (no audio stream). | Bọc tách audio + gọi Groq trong `try/except`; nếu không có audio stream hoặc Groq lỗi, log cảnh báo `[WARN]` và trả về `segments = []` để các tầng hình ảnh (Shots, Frames, Motion, OCR) vẫn chạy tiếp. |

### Mức P1 — Sai dữ liệu / Trải nghiệm kém
| Mã | File + Dòng code | Triệu chứng / Bằng chứng log | Nguyên nhân gốc | Đề xuất hướng fix phổ quát |
| :--- | :--- | :--- | :--- | :--- |
| **P1-1** | `unpacker/telemetry.py:111`, `196` | Có nguy cơ ném `UnicodeDecodeError` trên Windows khi `ffprobe` trả về metadata (tên file, tag) chứa tiếng Việt có dấu. | Gọi `subprocess.run(..., text=True)` nhưng không truyền `encoding="utf-8", errors="replace"`, khiến Python dùng codepage mặc định của Windows (`cp1252`/`cp1258`). | Thêm `encoding="utf-8", errors="replace"` vào mọi lệnh `subprocess.run(..., text=True)` trong `telemetry.py`. |

### Mức P2 — Tối ưu tốc độ & UX
| Mã | File + Dòng code | Triệu chứng / Bằng chứng log | Nguyên nhân gốc | Đề xuất hướng fix phổ quát |
| :--- | :--- | :--- | :--- | :--- |
| **P2-1** | `video_unpacker.py` (dòng log `[UNPACKER v2.0]`) | Khi chạy CLI `video_unpacker.py`, log vẫn in `[UNPACKER v2.0]` dù gói cập nhật là `v2.3`. | Chuỗi phiên bản hardcode trong `video_unpacker.py` chưa được đồng bộ lên `v2.3` (hoặc chưa import từ `unpacker/config.py`). | Đồng bộ chuỗi version về một hằng số `APP_VERSION = "v2.3"` trong `unpacker/config.py` và dùng chung cho cả `app.py` lẫn `video_unpacker.py`. |

---

## 3. Kiểm định `SHOT-BY-SHOT TIMELINE` (Video chạy thử)

*Không có dữ liệu `pack_for_ai.md` để trích xuất:* Lần chạy thử `video_unpacker.py "_uploads\DfqcXK3PI8v.mp4" --mode balanced --force` dừng ở Layer 2 do lỗi `401 Invalid API Key` từ Groq API, và thư mục `unpacked\DfqcXK3PI8v` hiện không chứa file `pack_for_ai.md`. Cần cập nhật `GROQ_API_KEY` hợp lệ trong `.env` (hoặc áp dụng fix **P0-1** fallback không thoại) rồi chạy lại để kiểm định bảng `SHOT-BY-SHOT TIMELINE`.
