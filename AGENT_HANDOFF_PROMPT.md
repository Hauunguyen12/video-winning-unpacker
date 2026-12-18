# AGENT HANDOFF & ANALYSIS PROMPTS — VIDEO WINNING UNPACKER

File này chứa 2 bộ prompt sẵn sàng copy-paste:
1. **Prompt 1 (Cho Coding Agent local: Antigravity / Cursor / Claude):** Cài đặt môi trường, kiểm thử, và tinh chỉnh/mở rộng code đúng chuẩn UI `info_frontend_ui_ux.md`.
2. **Prompt 2 (Cho AI phân tích video: Antigravity / Google AI Studio):** Dán kèm `@pack_for_ai.md` + `@contact_sheet_hook.jpg` + `@contact_sheet_body_01.jpg` để bóc công thức winning & chuyển thể kịch bản.

---

## 1. PROMPT GIAO VIỆC CHO CODING AGENT LOCAL (ANTIGRAVITY / CURSOR / CLAUDE)

```text
Bạn là kỹ sư phụ trách vận hành và hoàn thiện dự án `video-winning-unpacker` trong thư mục hiện tại.

### Bối cảnh & Chuẩn bắt buộc
1. Đọc kỹ `README.md` và `info_frontend_ui_ux.md` ở thư mục gốc dự án trước khi sửa bất kỳ dòng code hay giao diện nào.
2. Mọi chỉnh sửa giao diện trong `web/index.html` bắt buộc tuân thủ 100% `info_frontend_ui_ux.md`:
   - Tỷ lệ 65% Editorial Minimalism + 35% Modern SaaS Utility.
   - Dark Mode mặc định (`#0A0A0B` / `#111113` / `#17171B`) + Light Mode giấy ngà ấm (`#F7F5F0` / `#EFECE5` / `#FDFCFA`), Specular Top-Edge `inset 0 1px 0 var(--specular-top)`, Subtle Grain `0.025`.
   - Bộ 3 font chuẩn tiếng Việt: `Source Serif 4`, `Inter`, `JetBrains Mono` (micro-label `[ SECTION ]`).
   - Keyboard-first UX (`⌘K` Command Palette, `F` Focus Mode, `ESC` Lightbox/Modal).
   - Tuyệt đối không dùng gradient tím/neon hay UI generic.

### Nhiệm vụ khởi chạy & kiểm thử ngay bây giờ
1. Kiểm tra `python --version`, `ffmpeg -version`, `ffprobe -version` trên máy. Nếu thiếu FFmpeg trên Windows, hướng dẫn lệnh `winget install Gyan.FFmpeg`.
2. Tạo `.venv`, cài `requirements.txt`, kiểm tra file `.env` (tạo từ `.env.example` nếu chưa có).
3. Chạy kiểm thử CLI trên 1 video `.mp4` mẫu bằng `python video_unpacker.py "<path_to_mp4>" --mode balanced` và xác nhận thư mục `unpacked/<slug>/` có đủ:
   - `pack_for_ai.md`
   - `contact_sheet_hook.jpg`
   - `contact_sheet_body_01.jpg`
   - `keyframes_start/*.jpg`
   - `meta.json`
4. Chạy `python app.py` để bật Local Web UI tại `http://127.0.0.1:8765`, kiểm tra upload drag-and-drop, dán folder local, preview contact sheet lightbox, và nút "Copy Prompt Đưa Cho AI".
5. Báo cáo ngắn gọn kết quả test và liệt kê mọi lỗi (nếu có) để tôi duyệt trước khi nâng cấp thêm tính năng (như đồng bộ `meta.json` lên Google Sheets / Hook Vault).
```

---

## 2. PROMPT PHÂN TÍCH WINNING VIDEO (DÁN VÀO ANTIGRAVITY HOẶC GOOGLE AI STUDIO)

> **Cách dùng:** Bấm nút **"Copy Prompt Đưa Cho AI"** trên Web UI (hoặc đính kèm `pack_for_ai.md` + `contact_sheet_hook.jpg` + `contact_sheet_body_01.jpg` trên Google AI Studio) rồi dùng mẫu dưới đây:

```text
Dựa trên `pack_for_ai.md` và các tấm `contact_sheet_*.jpg` đính kèm, hãy mổ xẻ video winning này theo chuẩn UGC / Omni / Seedance:

1. **Hook 0:00–0:03.5 (Visual + Audio):**
   - Action Visual trong 3 giây đầu đang làm gì để chặn lướt (Pattern Interrupt)?
   - Câu Hook thuộc nhánh nào trong 6 nhánh Hook Vault (`N1: Kitchen Mix`, `N2: THIS vs THIS`, `N3: Blame-Shift`, `N4: Never Ever`, `N5: Skit`, `N6: 3 Signs`) và tại sao nó hiệu quả?
   - Đánh giá First-Word Delay & túi ASMR (nếu có).

2. **Nhịp cắt (ASL) & Chuyển động Camera (LEGO Motion):**
   - Phân bổ độ dài Shot ở Hook vs Body vs CTA.
   - Những chuyển động camera nào (`PUSH-IN`, `HANDHELD ARC SWAY`, `PAN`, `STEADY`) tạo cảm giác tự nhiên/chuyển đổi tốt nhất? Có đoạn nào dính `STATIC_RISK` hoặc `MUTE-SCRUB WARN` cần né không?

3. **Tốc độ thoại (WPS) & Cấu trúc thuyết phục:**
   - Nhịp WPS đang nằm ở dải nào (`Slow/Safe`, `Omni Sweet Spot`, hay `Seedance Viral Fast`) và biến thiên ra sao từ Hook tới CTA?
   - Tóm tắt khung sườn kịch bản theo từng khối thời gian (Hook -> Agitate/Demo -> Proof -> CTA).

4. **Chuyển thể kịch bản mới (Actionable Blueprint):**
   - Viết lại 1 bảng Shot-by-Shot Script giữ nguyên nhịp ASL, kiểu chuyển động camera và nhịp WPS của video winning này cho sản phẩm của tôi: **[ĐIỀN TÊN SẢN PHẨM / NGÁCH CỦA BẠN TẠI ĐÂY]**.
   - Ghi rõ đạo cụ cần chuẩn bị cho `@image_3` (Start-Frame) của từng Shot quan trọng.
```
