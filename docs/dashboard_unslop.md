# Tổng quan AI Stock — Unslop, 21/11/2026

## Mốc và hướng thiết kế

Đọc AGENTS.md, run.ps1, template/CSS/JS hiện có và ba skill trước khi sửa. AGENTS.md chủ yếu là onboarding Vnstock; không chạy lại setup hoặc đổi thư viện trong lượt UI. Flask chạy cổng riêng 5011, Edge headless. Ảnh trước sửa lấy từ app thật, khớp ảnh người dùng gửi: 1 dòng cổ phiếu, 5 tín hiệu, 30 phiên VNINDEX. Không thêm dữ liệu mẫu vào database.

Ba vấn đề: dải chỉ số cao, biểu đồ mobile bị thu nhỏ; tín hiệu dài cạnh bảng ít dòng tạo khoảng trống; điểm tròn và lớp nền/viền quá nhiều so với thông tin chính.

- Product: đọc thị trường cuối phiên và danh mục đầu tư Việt Nam.
- Character: điềm tĩnh, chính xác, tập trung.
- World: bảng giao dịch cuối phiên, số liệu và ngày phiên.
- Moments: đường VNINDEX lớn và giá trị/lãi lỗ danh mục.
- Signature: ngày phiên đi cùng giá; chỉ màu tài chính mang nghĩa.

## Triển khai

Chỉ chỉnh ba file runtime có sẵn và thêm một stylesheet:

- `templates/base.html`: thêm block `page_styles` rỗng, các trang khác không nạp CSS mới.
- `templates/dashboard.html`: dải chỉ số gọn, biểu đồ/danh mục khoảng 2:1 desktop, các khu cổ phiếu/tín hiệu theo chiều dọc toàn chiều rộng. Giữ ID, link và event hook.
- `static/js/dashboard_page.js`: chỉ đổi renderer SVG: một đường, ba mốc trục, marker cuối; hover/focus giữ ngày/giá từng điểm. ResizeObserver giữ nhãn 12 px khi đổi kích thước; không tạo request khi resize. Ngắt observer cũ trước khi tải lại để không vẽ đè trạng thái rỗng/lỗi.
- `static/css/dashboard_overview.css`: chỉ nạp ở Tổng quan, selector theo `body[data-page="dashboard"]`; bảng cuộn trong vùng riêng, cột mã giữ khi cuộn mobile. Giảm nền/viền thẻ tín hiệu, giữ phân cấp bằng khoảng cách và cỡ chữ.

`dashboard.css` cũ được bảo toàn theo hash ban đầu vì `templates/index.html` legacy còn tham chiếu. Sidebar đã có Tin tức & cảm xúc đúng hệ thống từ trước, không cần sửa thêm. API, công thức, giá/đơn vị, ngày phiên, Ollama, PhoBERT và dữ liệu lưu không đổi. Tất cả handler cập nhật/tìm mã/chat được giữ. Không thêm dependency ứng dụng.

Nhãn đổi: bỏ dấu chấm cuối mô tả đầu trang; “30 phiên đã lưu gần nhất · Dữ liệu cuối phiên” thành “30 phiên gần nhất đã lưu” (đầu trang vẫn nêu cuối phiên); chú thích biểu đồ ghi số điểm và giới hạn trục để giải thích vùng giá được phóng đại. Lời giải thích AI vẫn giữ nguyên trong template, ẩn ở Tổng quan để tránh lặp.

## Đo bố cục cùng dữ liệu

Tọa độ là hộp chứa biểu đồ, gồm SVG, ngày và chú thích. Số liệu trước/sau dùng cùng các GET payload thật được phát lại trong trình duyệt để tránh dữ liệu thay đổi giữa hai ảnh.

| Viewport | Vị trí đầu biểu đồ | Kích thước vùng biểu đồ | Chiều rộng toàn trang |
|---|---|---|---|
| 1440 px | 385 → 328 px | 642 × 262 → 757 × 365 px | 1440 → 1440 px |
| 390 px | 529 → 422 px | 324 × 150 → 358 × 297 px | 390 → 390 px |

Desktop: danh sách 5 tín hiệu từ khoảng 567 xuống 391 px, không còn đặt cạnh bảng 1 dòng. Mobile: một cột theo thứ tự đọc, giữ nguyên nội dung 5 tín hiệu nên danh sách được phép cao hơn để đọc lý do và ngày.

## Kiểm thử

- `scripts/verify_dashboard_unslop.py before|after`: 1440×900 và 390×844; biểu đồ có đủ 30 điểm nguồn, không tràn ngang; Chat AI mở/đóng; menu mobile và Escape; focus bàn phím; tìm `hpg` điều hướng `/analysis/HPG`; nút cập nhật gửi đúng một POST và tải lại vùng dữ liệu. POST được chặn và trả fixture ở trình duyệt, không thực thi EOD thật hoặc ghi database. Kiểm tra biểu đồ rỗng, lỗi 503 và nút thử lại khôi phục biểu đồ.
- 65 unittest đạt, không sửa test nghiệp vụ. `node --check static/js/dashboard_page.js` đạt.
- Rà Git diff và hash so với thời điểm bắt đầu: chỉ ba runtime file cũ ở trên thay đổi; stylesheet mới nạp riêng. Giữ nguyên các thay đổi chưa commit có từ trước lượt này.
- Log và ảnh trong `docs/verification/dashboard-unslop*`. Ảnh `before/after-1440.png` và `before/after-390.png` là toàn trang; hậu tố `-viewport.png` là vùng màn hình đầu.

## Checker thiết kế: giới hạn và kết quả chưa đạt

Đã chạy Hallmark sloplint với scope app. Nó báo 4 FAIL, 2 REFLEX, 1 WARN: placeholder “—”; không tìm thấy focus/active/disabled qua kế thừa Jinja và CSS nạp ngoài; yêu cầu clip html/body; rule disabled vẫn báo dù selector đã có nền/chữ/cursor/opacity và handler đặt native disabled. Không thêm clip toàn trang để che lỗi tràn hoặc đổi CSS các trang khác. Các trạng thái thực tế và không tràn ngang được kiểm tra bằng Edge/Playwright. Render tier Hallmark không chạy vì thiếu puppeteer-core; không cài thêm dependency, dùng Edge/Playwright để chụp và xem ảnh.

Taste consistency đã chạy trình duyệt ở 1440/390, tắt kiểm tra rhythm/tiles/motion của landing. Công cụ vẫn báo 29 FAIL, 52 WARN, gồm yêu cầu hero, ảnh/chú thích, khoảng cách các section và nhãn trường/focus thuộc shell/chat cũ. Không coi là checker đạt. Giữ ngày/đơn vị/chú thích biểu đồ theo yêu cầu tài chính, không sửa shell/chat ngoài phạm vi để chạy theo linter landing. Kiểm tra chuyên biệt bằng Playwright và xem ảnh là bằng chứng nghiệm thu bố cục cho lượt này.

Chưa xác minh tạo dữ liệu EOD mới hoặc câu trả lời Ollama thật; trạng thái Ollama được mock offline trong ảnh so sánh, còn GET tài chính lấy từ dữ liệu lưu thực tế trước sửa.

## Chạy và tài liệu

Từ repo: `.\run.ps1`, mở `http://127.0.0.1:5000/`, Ctrl+F5 nếu trình duyệt giữ template/CSS cũ. Khởi động lại Flask nếu chạy không có template auto reload.

Áp dụng Unslop của **Damir Sokolovsky**, [CC BY 4.0](https://github.com/heydamir/unslop), giữ ghi nhận trong CSS. Hallmark đọc từ `.agents/skills/hallmark/SKILL.md` và hướng dẫn app screens/redesign/data viz/craft; Taste từ `.agents/skills/design-taste-frontend/SKILL.md`. Chỉ áp dụng phần phù hợp dashboard; không thêm hero, ảnh trang trí, shader hoặc hiệu ứng landing page.
