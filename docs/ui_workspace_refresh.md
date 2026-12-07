# AI Stock — cập nhật giao diện (21/11/2026)

## Phạm vi

Giữ Flask, Jinja, CSS và JavaScript thuần. Không thêm dependency của ứng dụng. Không chỉnh API, công thức, dữ liệu đã lưu, scorer, FHSC, Ollama hoặc PhoBERT. Thư mục làm việc thực tế: `D:\Graduate project\Graduate project`.

## Thay đổi

- Chung: nền tối trung tính, màu hành động xanh dương, chữ số đồng độ rộng, cột số căn phải, lề trang thống nhất, focus bàn phím và trạng thái tương tác. Bảng rộng cuộn trong vùng bảng. Sidebar có mục Tin tức & cảm xúc với icon và trạng thái chọn theo URL/hash. Nút Chat AI nhỏ hơn, có khoảng trống cuối nội dung.
- Tổng quan: dải chỉ số gọn, biểu đồ VNINDEX và danh mục đầu trang; hiệu quả và phân bổ cùng khu vực; tín hiệu theo hàng.
- Bộ lọc: mã và nút chạy cùng khu vực, kết quả lên cao, giữ bộ lọc nhanh; ngưỡng chi tiết trong Bộ lọc nâng cao. Việt hóa nhãn chạy, điều kiện, sắp xếp và nguồn kết quả.
- Phân tích: giảm chỉ số điểm lặp ở Tổng quan; nến và khối lượng đầu tab Kỹ thuật; nhóm định giá/sinh lời, cấu trúc vốn, tăng trưởng và dòng tiền. Giữ riêng chỉ tiêu ngân hàng, lý do thiếu dữ liệu và các tab còn lại. Không đổi luồng tự tải cơ bản sau khi tải giá.
- Theo dõi/Danh mục: bảng gọn, giữ ngày giá khi payload có; hiệu quả và phân bổ gần nhau, giữ đầy đủ thao tác và các phần AI/rủi ro/tin tức.
- Báo cáo, Tin tức, Cài đặt: cùng typography và khoảng cách; báo cáo chuyển thành hàng có lý do, ngày, chi tiết và Mở phân tích.

## File chính

`static/css/workspace.css`; `templates/base.html`; `templates/components/sidebar.html`; `templates/dashboard.html`; `templates/screener.html`; `templates/stock_analysis.html`; `templates/portfolio.html`; `templates/watchlist.html`; `static/js/common.js` (định dạng phần trăm tiếng Việt); `static/js/shell.js`; `static/js/analysis_page.js`; `static/js/screener_page.js`; `static/js/reports_page.js`. Các nhãn trang còn lại được bỏ eyebrow trang trí. Các ID, route và handler nghiệp vụ được giữ.

Kiểm thử: `scripts/verify_design_refresh.py`, `scripts/verify_ui_redesign.py`; cập nhật kỳ vọng nhãn tiếng Việt trong `tests/test_screener_phase5_completion_v1.py`.

## Kiểm chứng

- 65 unittest đạt. Log: `docs/verification/design-unittest.log`.
- Edge headless: 24 tổ hợp trang/kích thước (8 trang ở 1440, 1024, 390 px), các tab phân tích, không lỗi JavaScript, không tràn ngang toàn trang. Log: `docs/verification/design-after.log`.
- Regression trình duyệt: 42 lượt trang ở 1920, 1440, 1366, 1024, 768, 390 px; chạy/lọc/sắp xếp bộ lọc; thêm/sửa/xóa vị thế; thêm/xóa mã theo dõi; menu mobile; Chat AI và Markdown/link an toàn; tab phân tích; nút AI danh mục và ngữ cảnh tin tức. Log: `docs/verification/design-flows.log`.
- Kiểm thử dùng SQLite tạm cho thao tác ghi, fixture trình duyệt cho các dịch vụ ngoài. Ảnh có nhãn dữ liệu mô phỏng. Payload HPG được phát lại từ artifact đối chiếu có sẵn. Không dùng fixture để báo kết nối nguồn thật thành công.
- Chưa xác minh FHSC/Ollama thật trong lượt giao diện này. Không sửa các phép tính hoặc bản tóm tắt có sẵn trong payload.
- Git status/diff báo “this operation must be run in a work tree” ở thư mục hiện tại; đã rà các phần sửa trực tiếp, chưa thể xác nhận diff bằng Git. Không sửa metadata Git hoặc reset thay đổi có sẵn.

Ảnh trước/sau: `docs/verification/design-refresh/before/` và `docs/verification/design-refresh/after/`, gồm màn hình kỹ thuật `candles-*.png`.

## Chạy

Tại thư mục repo dùng PowerShell: `.\run.ps1`. Script dùng `$env:USERPROFILE\.venv\Scripts\python.exe`, chạy Flask trên cổng 5000; không có bước build frontend riêng. Nếu trình duyệt giữ CSS cũ, dùng Ctrl+F5.

## Tài liệu thiết kế và ghi nhận

- [Unslop](https://github.com/heydamir/unslop), Damir Sokolovsky, CC BY 4.0: tham khảo README, SKILL.md và danh sách dấu hiệu thiết kế; áp dụng giảm thẻ lồng, nhãn trang trí, khoảng trống và copy lặp. Đây là bản điều chỉnh cho stack hiện có.
- [Hallmark](https://github.com/Nutlope/hallmark): tham khảo README, hướng dẫn thiết kế lại; áp dụng thống nhất typography, nhịp khoảng cách và tương tác.
- [Taste Skill](https://github.com/Leonxlnx/taste-skill): tham khảo README để chọn bố cục theo tác vụ và kiểm tra nhiều kích thước.

Dùng các repo làm tài liệu thiết kế, không cài dependency hoặc chuyển stack theo ví dụ của chúng.
