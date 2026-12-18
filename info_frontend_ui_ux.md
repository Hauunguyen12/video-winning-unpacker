# Frontend, UI & UX Design System (`info_frontend_ui_ux.md`)

Tài liệu chuẩn hóa hệ thống thiết kế Frontend, UI và UX cho các sản phẩm web, công cụ BYOK, SaaS cá nhân và hệ sinh thái của **Nguyễn Công Hậu** (`nguyenconghau.id.vn` / `diary.nguyenconghau.id.vn`).  
*Mục đích: thả thẳng file này vào thư mục gốc dự án để AI coding agent (Antigravity, Cursor, Claude) đọc và tuân thủ đồng bộ trên mọi app mới.*

## 1. Triết lý thẩm mỹ (Design Direction)

- **Tỷ lệ vàng:** **65% Editorial Minimalism (Ấn phẩm tối giản + Lưới cấu trúc hairline)** kết hợp **35% Modern SaaS Utility (Tương tác mượt, tiện ích cao)**.
- **Cảm giác thị giác:** Tĩnh, sắc nét, có chiều sâu bề mặt (tactile depth), ưu tiên khả năng đọc và tốc độ thao tác thay vì hiệu ứng phô trương.
- **Nguyên tắc phân cấp:** Dùng **chất liệu chữ (Serif / Sans / Mono)**, **độ sâu 3 lớp nền**, và **đường kẻ mảnh `1px` (hairline)** để tạo cấu trúc — không lạm dụng đổ bóng dày hay gradient màu mè.

## 2. Hệ màu & Chiều sâu bề mặt (Color & Surface Tokens)

Mọi app bắt buộc hỗ trợ đủ **Dark Mode (mặc định, nền than chì sâu)** và **Light Mode (giấy ngà ấm, không dùng trắng gắt `#FFFFFF` làm nền chính)** thông qua CSS Custom Properties.

| Token CSS | Dark Mode (`html.dark`) | Light Mode (`:root`) | Vai trò sử dụng |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#0A0A0B` | `#F7F5F0` | Nền trang chính (lớp sâu nhất) |
| `--bg-surface` | `#111113` | `#EFECE5` | Sidebar, card mặc định, code block, input |
| `--bg-elevated` | `#17171B` | `#FDFCFA` | Card hover, modal, popover, nút active |
| `--text-primary` | `#EDEAE4` | `#151412` | Tiêu đề, nội dung chính (WCAG >= 4.5:1) |
| `--text-secondary` | `#A09D95` | `#5A5750` | Mô tả phụ, trích đoạn, menu chưa chọn |
| `--text-faint` | `#67655F` | `#8C887E` | Metadata, nhãn `[ SECTION ]`, timestamp, phím tắt |
| `--border-hairline` | `#222228` | `#E0DDD4` | Đường chia bố cục, viền card mặc định `1px` |
| `--border-strong` | `#34343E` | `#CCC7BA` | Viền hover, viền modal/popover, input focus |
| `--specular-top` | `rgba(255, 255, 255, 0.06)` | `rgba(255, 255, 255, 0.85)` | Viền sáng cạnh trên `1px inset` tạo khối nổi nhẹ |
| `--accent-emerald` | `#34B37B` | `#1B7F54` | Trạng thái online, link nội bộ, active indicator, CTA chính |
| `--accent-crimson` | `#D45B5B` | `#B43838` | Cảnh báo, lỗi, nút xóa, link gãy |

### Chiều sâu bề mặt bắt buộc
1. **Specular Top-Edge:** Mọi card, modal, floating button và code block dùng `box-shadow: inset 0 1px 0 var(--specular-top)` để tạo độ dày vật lý tinh tế trên nền tối.
2. **Subtle Paper/Film Grain:** Phủ lớp hạt mịn cố định toàn màn hình (`body::before`, SVG `feTurbulence`, `opacity: 0.025`, `pointer-events: none`) giúp nền không bị phẳng kỹ thuật số.

## 3. Hệ thống Typography (Chuẩn dấu tiếng Việt 100%)

Chỉ sử dụng bộ 3 font đã kiểm chứng hiển thị sắc nét toàn bộ dấu ghép tiếng Việt (`ắ`, `ằ`, `ệ`, `ữ`, `ộ`):

| Vai trò | Font Family | Trọng số | Cách dùng |
| :--- | :--- | :--- | :--- |
| **Editorial / Display** | `Source Serif 4`, Georgia, serif | `400`, `500`, `600`, `italic` | Tiêu đề H1/H2, brand mark (`Diary.`), tiêu đề card, blockquote |
| **UI & Body** | `Inter`, system-ui, sans-serif | `400`, `500`, `600` | Văn bản đọc chính (`0.98rem`, `line-height: 1.8`), menu, form, nút |
| **Technical / Meta** | `JetBrains Mono`, monospace | `400`, `500` | Nhãn khu vực `[ SECTION ]`, tags `#tag`, phím tắt `⌘K`, số liệu, code |

```css
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,500;0,8..60,600;1,8..60,400&display=swap');
```

- **Quy ước nhãn khu vực (Micro-labels):** luôn dùng `font-mono text-[10px] uppercase tracking-wider text-faint` bọc trong ngoặc vuông, ví dụ: `[ VAULT ]`, `[ SETTINGS ]`, `[ RECENTLY UPDATED ]`, `[ SOURCES ]`.

## 4. Bố cục, Khoảng cách & Responsive

- **Khung tối đa:** `max-w-[1440px] mx-auto` cho app nhiều cột; cột nội dung đọc hoặc form chính giới hạn `max-w-[70ch]` (mở rộng `74ch` ở Focus/Zen Mode).
- **Header (Topbar):** `sticky top-0 z-30 h-14 border-b border-hairline bg-canvas/85 backdrop-blur-md`. Bên trái là brand mark + breadcrumb phân tách bằng `/`; bên phải là cụm công cụ gọn (Search `⌘K`, Focus Mode, Theme Toggle).
- **Lưới phân vùng:** Chia khu vực bằng đường kẻ dọc/ngang `1px solid var(--border-hairline)` thay vì đặt mọi thứ vào từng hộp tách rời có bóng đổ lớn.
- **Bo góc (Border Radius):**
  - Input nhỏ, badge, phím tắt `kbd`, nút icon: `5px` – `6px` (`rounded-md`).
  - Card, code block, callout: `8px` – `10px` (`rounded-lg` / `rounded-xl`).
  - Modal, Command Palette, Popup nổi: `12px` (`rounded-xl`).
  - Trigger button nổi: `9999px` (`rounded-full`).

## 5. Thư viện thành phần & Quy chuẩn tương tác (UI/UX Patterns)

### Điều hướng & Bàn phím (Keyboard-First UX)
- **`⌘K` / `Ctrl + K`:** Mở Command Palette (tìm kiếm tức thì + chạy lệnh nhanh khi gõ `>`, hỗ trợ `↑` `↓` `Enter` `ESC`).
- **`F`:** Bật/tắt chế độ **Focus / Zen Mode** (ẩn thanh bên, lưu trạng thái vào `localStorage`, bỏ qua khi con trỏ đang nằm trong `input`/`textarea`).
- **`ESC`:** Đóng toàn bộ modal, drawer, lightbox, popover đang mở.
- **Trạng thái đọc:** Thanh tiến độ đọc mảnh `2px` sát mép trên cùng (`#reading-progress`) + mục lục Scroll-Spy tự highlight mục đang xem bằng vạch dọc `--accent-emerald`.

### Thành phần nội dung & Dữ liệu
- **Editorial Card (`.editorial-card`):** Nền `--bg-surface`, viền `--border-hairline`, cạnh trên specular, hover chuyển sang `--bg-elevated` + viền `--border-strong` (chuyển động `0.18s ease`).
- **Link ngữ nghĩa:** Link liên kết nội bộ dùng gạch chân nét đứt màu `--accent-emerald` (`decoration-dashed underline-offset-4`), di chuột vào hiện nền phủ nhẹ 14% emerald và thẻ Hover Preview Popover.
- **Code Block:** Có thanh header riêng hiển thị nhãn ngôn ngữ (`TS`, `BASH`, `JSON`) bên trái và nút `Copy` 1-click bên phải (đổi chữ thành `Copied` trong `1.4s`).
- **Callouts / Thông báo:** Nền `--bg-surface`, viền `1px`, thanh nhấn cạnh trái dày `3px` theo ngữ nghĩa (emerald cho Tip/Success, crimson cho Warning/Error, muted cho Note).
- **Media:** Ảnh có viền mảnh `1px`, bo góc `9px`, bấm vào mở **Image Lightbox** toàn màn hình với nền mờ `bg-black/80 backdrop-blur-md`.

## 6. Chuẩn kiến trúc Frontend cho các App BYOK & Static-First

- **Ưu tiên Static / Edge:** Xây bằng **Astro / React / Vite / Next.js (Static Export)**, deploy trên **Cloudflare Workers / Pages** (zero server maintenance, tốc độ edge).
- **Mô hình BYOK (Bring Your Own Key):**
  - API Key người dùng (Gemini, OpenRouter, OpenAI...) **chỉ lưu cục bộ trong `localStorage`**, tuyệt đối không gửi về server trung gian.
  - Luôn hiển thị ô `type="password"`, nút xóa key 1-click, link lấy key nhanh và ghi chú minh bạch về quyền riêng tư.
  - Ưu tiên các provider hỗ trợ gọi trực tiếp từ trình duyệt không bị chặn CORS (**Google Gemini API**, **OpenRouter**, **OpenAI**).
- **Tối ưu hiệu năng:** Không cài thư viện nặng khi CSS/JS thuần xử lý được; tải lười (lazy-load) các thành phần nặng (như Mermaid, Graph, AI corpus JSON) chỉ khi người dùng mở tới.

## 7. Những điều tuyệt đối tránh (Anti-Patterns)

- **KHÔNG** dùng bảng màu tím/neon gradient kiểu "AI template công nghiệp" hay glassmorphism lòe loẹt.
- **KHÔNG** dùng font `Newsreader` hoặc các font serif thiếu bộ dấu tiếng Việt đầy đủ (gây nhảy font, lệch dấu).
- **KHÔNG** dùng nền đen tuyệt đối `#000000` hoặc nền trắng tinh `#FFFFFF` gây chói mắt khi đọc lâu.
- **KHÔNG** nhồi nhiều widget cạnh tranh sự chú ý trên cùng một màn hình; luôn giữ khoảng thở (whitespace) rõ ràng giữa các khối.
- **KHÔNG** tạo animation giật/nảy thừa thãi — mọi transition giữ trong khoảng `150ms–200ms` với `ease`.

## 8. Tailwind Config & CSS Starter (Copy-Paste)

```js
// tailwind.config.mjs (trích đoạn chuẩn)
export default {
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Source Serif 4"', 'Georgia', 'serif'],
        sans: ['"Inter"', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        canvas: 'var(--bg-canvas)',
        surface: 'var(--bg-surface)',
        elevated: 'var(--bg-elevated)',
        ink: 'var(--text-primary)',
        muted: 'var(--text-secondary)',
        faint: 'var(--text-faint)',
        hairline: 'var(--border-hairline)',
        strong: 'var(--border-strong)',
        emeraldAccent: 'var(--accent-emerald)',
        crimsonAccent: 'var(--accent-crimson)',
      },
    },
  },
};
```

## 9. Prompt mẫu để áp dụng cho mọi dự án mới

Khi khởi tạo app mới trong Antigravity / Cursor / Claude, thả file `info_frontend_ui_ux.md` vào gốc dự án và thêm đoạn sau vào prompt:

```text
Đọc kỹ file `info_frontend_ui_ux.md` ở thư mục gốc dự án trước khi thiết kế hoặc viết code giao diện.
Tuân thủ 100% hệ màu CSS variables (Dark charcoal + Warm paper Light mode), bộ 3 font tiếng Việt (Source Serif 4 + Inter + JetBrains Mono), tỷ lệ 65% Editorial / 35% Modern SaaS, specular top-edge, subtle grain, và các quy chuẩn bàn phím/UX trong tài liệu này. Tuyệt đối không dùng style gradient tím hay UI generic.
```
