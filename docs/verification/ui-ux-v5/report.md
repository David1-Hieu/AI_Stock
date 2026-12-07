# AI Stock UI/UX V5 — nghiệm thu 2026-12-07

V5 đã triển khai trên working tree hiện tại, không commit. HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772` (main). Đọc AGENTS.md và bản yêu cầu V5 trước khi sửa; bảng truy vết trước sửa: [page-files.md](page-files.md). Áp dụng nguyên tắc Unslop đã đọc ở lượt này cho component/sự phân cấp, không thêm font hay thư viện.

## Môi trường và bằng chứng

Flask chính 5000 đã restart qua `pwsh -NoProfile -ExecutionPolicy Bypass -File "D:\Graduate project\Graduate project\run.ps1"`. PID 16272, Python `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, prefix `.venv` dùng chung, Vnstock 6.0.1, oapi 0.1.2. UI đọc bản lưu nên SDK chưa được import vào tiến trình mới tại lúc đo runtime; không dùng thông tin pip terminal khác để thay chẩn đoán tiến trình.

QA 5014 dùng SQLite sao và tắt scheduler. Xem ảnh sau là Flask 5000 thật, riêng API hội thoại chuyển sang SQLite sao cùng backend để giữ lịch sử người dùng. Ảnh trước V4 render trên bản sao dữ liệu trước sửa. Riêng metadata RSS thay đổi tự nhiên do scheduler main: kho1.064→1.066, thời điểm cập nhật thành công thay đổi; ba bài danh mục không đổi. Xem `_qa/news-background-difference.json`. Không tuyên bố hai ảnh News là phép so sánh metadata cố định. Tất cả PNG nguyên gốc, cùng Edge Edg/158.0.4370.61, zoom100%/DSF1, hai viewport yêu cầu. [ZIP](../../../outputs/ui-ux-v5/AI_Stock_UI_UX_V5.zip) · [README và chỉ mục/scrollY](../../../outputs/ui-ux-v5/README.md).

## Thay đổi theo màn hình

| Phạm vi | File chính thay đổi ở V5 |
|---|---|
| Chung, sidebar, topbar, trạng thái | `static/css/design_tokens.css`, `static/css/refinement_v5.css`, `templates/base.html`, `static/js/shell.js` |
| Tổng quan | `templates/dashboard.html`; quy tắc dashboard trong V5 và stylesheet hiện có |
| Bộ lọc | `static/css/screener_page.css`, `research_workspace.css`, V5; không đổi template/JS chạy lọc ở lượt này |
| Phân tích, Quý/Năm, 5 phiên | `static/js/analysis_page.js` chỉ wrapper/class; CSS V5; template phân tích giữ nguyên |
| Theo dõi | `templates/watchlist.html`, `static/js/watchlist_page.js` chỉ chip; CSS V5; sticky cột mã giữ nguyên |
| Danh mục, đồng bộ | `templates/portfolio.html`, `static/js/portfolio_page.js`, `static/js/exchange_eod_status.js` chỉ vị trí/class |
| Báo cáo, Tin tức, Cài đặt | CSS V5 trên markup/handler hiện có |
| Chat | `templates/components/chatbot.html`, CSS V5; backend và JS chat giữ nguyên |

11 stylesheet đang dùng được thay literal màu/kích thước bằng alias token: app, chatbot, components, intelligence, workspace, cyan_workspace, usability, refinement_v4, dashboard_overview, research_workspace, screener_page. Không sửa layout của template index cũ không phục vụ tám trang này; `dashboard.css` của nó vẫn giữ nguyên.

Cải thiện nhìn thấy: Dashboard hai hàng dùng chung cột 1,6:1; hero giá/ngày thẳng cụm; nhóm Quý/Năm thành segmented với metadata nguyên vẹn; ba nhóm 5 phiên có phân cách; toolbar Theo dõi gộp tìm/sắp xếp/thêm; nút đồng bộ lên header; Báo cáo giữ chip dài một dòng; News có chip đếm/nút cùng chiều cao; Cài đặt đưa nút trước disclosure; drawer chat dành riêng 400px cạnh nội dung, mobile thành sheet.

Trong lúc mở ảnh đã phát hiện và sửa tại CSS: sidebar vẫn chừa 224px trên mobile do specificity; report-summary chưa chuyển khỏi grid cũ khiến chữ ép dọc; compact sidebar che nội dung; sticky header Bộ lọc trong scroller đè dòng kết quả. Bảng Bộ lọc giờ thấy HPG đầu tiên ở y=591px, cao60, trong viewport900.

## Class/thuộc tính mới

`chat-launch-icon`, `page-actions`, `sync-meta-host`, `watch-toolbar`, `meta-line`, `sync-meta`, `sync-refresh`, `sync-schedule`, `sync-progress`, `period-toolbar`, `period-label`, `notice`, `notice--ok`, `chip`, `chip--accent/caution/positive/negative`, `is-ready/is-missing/is-offline`, `empty-state` (gắn vào ô AI chưa chạy). Wrapper fieldset/legend của định giá đổi thành div/span, thêm `role="group"` và `aria-label` từ đúng nội dung legend cũ. SVG chat thêm `aria-hidden="true"`. Đưa nguyên #chatAnalysisContext vào header, giữ ID. Không thêm/đổi id/name/value/data-* nghiệp vụ; không sửa copy. Biểu tượng ↗ của link là icon CSS, không đổi URL/text gốc.

## Kiểm tra hệ thống và bảo toàn

- [x] 48/48 tổ hợp không tràn ngang body; tất cả 5 tab, Quý/Năm, chart30/60/all đã kiểm tra ở sáu kích thước. Bảng rộng cuộn trong vùng bảng, không che cột bằng overflow-x hidden toàn trang.
- [x] Mỗi trang một H1; 0 text node đang hiển thị có computed font-size <12px trong tám trang, cả sáu kích thước; H2 và control dùng token. Mobile input16, nút chính44.
- [x] Topbar search/chat giữ nguyên vị trí x giữa tám trang ở từng viewport, scrollbar-gutter stable; desktop drawer không che hero, Escape đóng; mobile input→Tab→Gửi tiếp cận được.
- [x] Dashboard hai grid cùng tỷ lệ; lớp card24/16, bảng full-bleed. Header bảng chữ/numeric canh theo nội dung; nhãn tín hiệu cũ giữ ngày riêng; hai dòng lịch cập nhật dưới subtitle.
- [x] Focus-visible cyan; forced-colors/reduced-motion được giả lập ở browser. Contrast trên surface: chính 14.23:1, phụ 8.33:1, nhỏ 5.94:1; nút cyan/ink 9.66:1. Các giá trị này là bảng màu nền chuẩn, không suy rộng thành chứng nhận accessibility toàn bộ app.
- [x] Chỉ thay source trình bày so với snapshot đầu lượt; hash backend/Python/requirements/.env/config không đổi. Tests không sửa. Đối chiếu contract template/id/name/value/data-* giữ đủ; số fetch/setInterval/requestAnimationFrame và chuỗi API không tăng, renderMiniChart nguyên vẹn.
- [x] 359/359 unittest đạt trong 124.361 giây: `& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py"`. Có warning mô phỏng có chủ đích, tổng kết OK.
- [x] 0 JS exceptions ở 48 tổ hợp và 9 ca thao tác; 0 request nguồn ngoài được ghi trong harness QA. Không có network call mới trong source. Không tính scheduler sẵn có của main vào số0 này.
- [x] Ba trạng thái installed/missing/offline giữ cách suy luận cũ, thêm dot xanh/vàng/đỏ. Thực tế hiện “Ollama · Chưa có mô hình”; ready/offline được kiểm bằng response QA, không tuyên bố Qwen đã nạp.

## Thao tác QA chạy thật trên giao diện

- [x] Watchlist return: sort/filter/nonzero scroll
- [x] Chat suggestion on saved PVD: no source fetch
- [x] Screener run, sort, advanced disclosure retains state and partial result
- [x] Background analysis: leave during finance, restore same job and F5
- [x] Finance failure keeps price/chart; isolated retry
- [x] PVD pending response does not overwrite ACB
- [x] Desktop compact sidebar and keyboard focus
- [x] Mobile menu, table ends, chat keyboard access
- [x] Reduced motion and forced colors

Những ca worker/screener chủ động dùng payload PVD/HPG/ACB đã lưu, phát lại qua service QA; lỗi tài chính/SSI được mô phỏng, không thay dữ liệu trong ứng dụng chính. Job/step/events và giá trị so sánh ở `_qa/interactions.json`; mỗi lượt rời trang/F5 chỉ một lần finance, nguồn ngoài0. Giá trị Quý PVD 17,38 /0,91 /975; Năm2025 15,17 /0,94 /1.868 giữ nguyên ở mọi viewport. Câu RSI trả 50,74, mốc trước53,42, giảm2,68 đúng bản PVD01/12.

Lượt quay lại trên main: sort symbol, filter rỗng, scrollY 132→132; không cuộn tay sau quay lại. Ca QA riêng giữ147→147 và filterPVD. V4/V5 khác chiều cao trang nên ảnh luồng tự nhiên có scrollY khác giữa phiên bản; bốn ảnh20a–d mỗi kích thước giữ tuyệt đối scrollY V4.

## Những yêu cầu không ép để giữ ràng buộc cứng

- Không đổi hàm vẽ/scale/geometry để ép volume đúng22%; giữ màu nến/đơn vị/số phiên. Chỉ CSS bề mặt/kích thước/chữ.
- Header sticky Bộ lọc top62 khi bảng vừa khung; khi thiếu chiều rộng dùng top0 trong scroller ngang để tránh che dòng dữ liệu. Không đổi cơ chế sticky của Watchlist.
- Header chat min56 và tự giãn theo context/trạng thái; không cắt lời cảnh báo để ép cao56. Báo cáo tự cao theo nội dung, không cắt mô tả để ép64px.
- Mục mobile ghost40 xung đột yêu cầu chạm44: chọn44. Radio được style bằng :has() trên label bọc input hiện có, giữ name/value, không dựng radio giả.
- Alias legacy giữ một số kích thước chart/table/control cũ ngoài thang spacing để tránh đổi geometry; màu/px active stylesheet được tập trung trong design_tokens. Media/container breakpoint vẫn là literal vì CSS var không dùng được ở điều kiện. `static/css/dashboard.css` giữ hex vì chỉ phục vụ template index cũ ngoài tám trang; mã JS vẽ chart còn literal được giữ do ràng buộc không sửa hàm.
- Chưa thử mobile bàn phím ảo/IME trên máy thật, chưa chạy lại dữ liệu FHSC, Qwen inference hoặc checkpoint PhoBERT. Không có dữ liệu giả đưa vào source/UI chính.

## Ảnh tiêu biểu

| Trạng thái | V4 | V5 |
|---|---|---|
| Tổng quan desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/01-dashboard.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/01-dashboard.png) |
| Bộ lọc desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/02-screener.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/02-screener.png) |
| PVD mobile | [Trước](../../../outputs/ui-ux-v5/before/mobile/03-analysis-overview.png) | [Sau](../../../outputs/ui-ux-v5/after/mobile/03-analysis-overview.png) |
| Chat drawer desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/12a-chat-open.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/12a-chat-open.png) |

ZIP đã mở lại/giải nén, kiểm CRC và zlib, đối chiếu hash, rồi Edge decode thành công 100/100 PNG từ chính thư mục giải nén (`_qa/browser-png-decode.json`).

Bằng chứng máy đọc: `_qa/verification.json`, `interactions.json`, `extra-checks.json`, `source-guard.json`, `main-runtime.json`, `unittest.log`, `before-manifest.json`, `after-manifest.json`, `png-integrity.json`. Các file QA và DB không nằm trong ZIP.
