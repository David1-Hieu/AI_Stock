# AI Stock: Tổng quan, Bộ lọc, Phân tích — 21/11/2026

## Mốc và nguyên tắc

Đọc AGENTS.md và các template/CSS/JS đang phục vụ ba route, chạy Flask cổng riêng 5011, chụp trước khi sửa. Không thực hiện lại hướng dẫn cài Vnstock/onboarding trong AGENTS.md vì đây là lượt UI.

Unslop làm chính: sản phẩm dành cho đọc thị trường Việt Nam cuối phiên; tính cách điềm tĩnh, chính xác, tập trung; thế giới bảng giao dịch và nhật ký phiên; điểm nhấn nằm trong biểu đồ và số liệu; dấu nhận diện là giá luôn đi cùng ngày phiên. Giữ brand xanh của AI Stock. Hallmark dùng hướng dẫn app screen, craft, trạng thái và data viz. Taste dùng nguyên tắc kiểm tra nhiều viewport, mép nội dung, khả năng đọc và không tràn. Không áp dụng hero/ảnh trang trí/hiệu ứng landing.

Ba ảnh người dùng cung cấp chỉ làm tham chiếu thứ tự đọc: Koyfin cho nhóm thị trường/dữ liệu phụ, TradingView cho toolbar sát bảng, Robinhood Legend cho cụm mã/giá/ngày/biểu đồ. Không sao chép thương hiệu, dữ liệu hoặc thêm chỉ báo từ ảnh.

## Thay đổi theo màn hình

- Tổng quan: bỏ dải KPI tách rời; VNINDEX, giá đóng cửa, đơn vị và ngày ngay trong đầu biểu đồ; VN30 là số liệu phụ cạnh đó. Thị trường/danh mục khoảng 2:1 ở desktop, xếp đọc tuần tự ở mobile. Số vị thế đặt trong danh mục, số mã theo dõi trong tiêu đề danh sách. Thị trường và danh mục dùng cùng bề mặt dữ liệu sáng hơn nền trang. Giá trị/lãi lỗ/tổng vốn/phân bổ giữ nguyên cách tính. Cổ phiếu và tín hiệu ngay bên dưới, hàng desktop/tablet cao 64 px; phần nhãn đủ rộng cho hành động dài, mobile được tăng chiều cao theo nội dung.
- Bộ lọc: ô nhập/chip, số mã và nút chạy chung một hàng desktop. Hành động phụ ở hàng nhẹ hơn. Bộ lọc nhanh, nâng cao và sắp xếp cùng toolbar ngay trước bảng; nâng cao vẫn là native details, thu gọn không xóa giá trị. Bảng cuộn trong vùng riêng, header sticky. Sửa ưu tiên CSS mint cũ để nút chạy theo màu xanh chung.
- Phân tích: mã ACB, giá 19,60, ngày 20/11/2026, đơn vị và nhãn GIẢM cùng cụm trước dải điểm; form đổi mã nằm cạnh. Tổng điểm nổi bật, bốn thành phần gọn; RSI/P/E/ROE cùng hàng. Thành công là dòng gọn, lỗi/cảnh báo vẫn giữ nổi bật. Biểu đồ nến/khối lượng vẫn đứng trước chỉ báo ở tab Kỹ thuật; chiều rộng SVG theo vùng nội dung để nhãn không bị thu nhỏ trên mobile. Giữ Cơ bản, Theo dõi 5 phiên, Nhận định AI và form PhoBERT.

## File runtime của lượt này

- `templates/dashboard.html`
- `templates/screener.html`
- `templates/stock_analysis.html`
- `static/js/analysis_page.js`: chỉ renderer giá/ngày, bố cục ba tỷ số và chiều rộng SVG.
- `static/css/research_workspace.css`: file mới, nạp sau stylesheet cũ ở đúng ba trang; token riêng được ánh xạ trong body của ba trang.

Không sửa base/sidebar/CSS toàn cục hoặc các trang khác trong lượt này. Sidebar/tìm mã/Chat AI giữ hệ thống hiện có. Không đổi route, API, source, scorer, công thức, đơn vị, dữ liệu lưu, Ollama hoặc PhoBERT. Không thêm dependency ứng dụng. Không sửa unittest để vượt kiểm tra. Bản sao nguồn đầu lượt và diff riêng: `docs/verification/three-screen-design/source-before/`, `changes-this-turn.diff`; hash xác nhận backend và các runtime file ngoài phạm vi không đổi.

## Cùng mã, cùng dữ liệu

Trước/sau dùng cùng dữ liệu lưu của Tổng quan và kết quả Bộ lọc (FPT). GET payload được ghi trước, phát lại trong trình duyệt ở cả hai pha. ACB dùng `docs/verification/finance-browser-payload-ACB.json`, bản ghi endpoint đã có trong repo, cùng phạm vi technical → full và cùng dữ liệu cho trước/sau. Không gọi lại FHSC để đo kết nối mới trong lượt UI.

Giá ACB vẫn 19,60 nghìn đồng/cp, phiên 20/11/2026; P/E 7,89; ROE 17,6% (hiển thị làm tròn như cũ); điểm cơ bản 65,0; tổng điểm 58,7. Không thay đổi giá trị gốc. Không đổi dữ liệu thiếu thành 0.

## Kết quả đo bố cục

| Viewport | Đầu dòng kết quả Bộ lọc, trước → sau | Chiều cao dải điểm Phân tích, trước → sau | Chiều rộng toàn trang sau |
|---|---|---|---|
| 1440 px | 763 → 501 px | 127 → 109 px | 1440 px |
| 1024 px | 832 → 579 px | 253 → 115 px | 1024 px |
| 390 px | 1221 → 797 px | 357 → 238 px | 390 px |

Ba điều kiện ở 1440×900 đều đạt: VNINDEX và lãi/lỗ cùng vùng nhìn; tiêu đề bảng và dòng đầu Bộ lọc có trong màn hình; giá/ngày ACB trước dải điểm. 1024×900 và 390×900 không tràn ngang. Đã mở xem ảnh sau, chỉnh canh tiêu đề ở tablet, khoảng cách đầu trang ACB và nhãn tín hiệu dài. Kiểm tra riêng nội dung trong hàng tín hiệu không vượt đáy hàng ở 1440/1024.

## Kiểm thử

- `scripts/verify_three_screen_design.py before|after`: 9 tổ hợp trang/kích thước ở 1440, 1024, 390. Xác nhận giá/ngày ACB, ba tỷ số chung hàng, chuyển đủ năm tab không tạo request mới, nến/khối lượng còn hiện, bảng cuộn nội bộ, Chat AI mở/đóng.
- Luồng tìm mã lowercase `acb` điều hướng đúng ACB; chạy Bộ lọc và đảo sắp xếp; mở/đóng bộ lọc nâng cao giữ giá trị. POST chạy Bộ lọc dùng phản hồi kiểm thử riêng trong browser, không ghi database hoặc chạy thu thập thật.
- `scripts/verify_finance_loading_ui.py`: đạt tự tải tài chính sau biểu đồ, chống gọi trùng khi bấm tab/cùng mã, ACB→HPG không nhận phản hồi cũ, lỗi tài chính không làm mất biểu đồ; form cảm xúc độc lập được kiểm tra bằng phản hồi thử.
- 65 unittest đạt. `node --check static/js/analysis_page.js` đạt.
- Log: `docs/verification/three-screen-before.log`, `three-screen-after.log`, `three-screen-finance-flow.log`, `three-screen-unittest.log`.

Ảnh trước/sau và ảnh riêng kỹ thuật/tín hiệu ở `docs/verification/three-screen-design/`. Tên `before/after-<dashboard|screener|analysis>-<1440|1024|390>-viewport.png` là 900 px đầu; ảnh không có hậu tố viewport là toàn trang.

## Giới hạn và checker thiết kế

Hallmark sloplint đã chạy scope app trên ba template và CSS mới: log còn 8 FAIL, 6 REFLEX, 1 WARN. Các mục gồm thiếu focus/active/disabled khi linter đọc Jinja tách CSS, yêu cầu clip html/body, placeholder thiếu dữ liệu “—”, cảnh báo disabled dù CSS có nền/chữ/cursor và native disabled trong handler; placeholder dấu ba chấm của form được giữ theo contract hiện có. Không che tràn bằng clip hoặc sửa toàn bộ shell để chạy theo checker. Render tier Hallmark thiếu puppeteer-core nên không chạy; Edge/Playwright đã thực sự render và kiểm tra cả ba viewport thay thế, không tuyên bố Hallmark/Taste gate đạt toàn bộ. Taste được dùng cho nguyên tắc kiểm tra ứng dụng, không chạy gate landing page đòi hero/ảnh/hiệu ứng.

Chưa kiểm tra thu thập mới từ FHSC, chạy EOD thật, câu trả lời Ollama thật hoặc độ chính xác mô hình PhoBERT trong lượt này. Đây là kiểm thử giao diện trên dữ liệu đối chiếu cố định; các tích hợp và pipeline được giữ nguyên.

## Chạy demo

Từ repo dùng `.\run.ps1`, mở `http://127.0.0.1:5000/`, `/screener`, `/analysis/ACB`. Khởi động lại Flask và Ctrl+F5 nếu đang giữ template/CSS cũ.

Ghi nhận Unslop của Damir Sokolovsky, CC BY 4.0, giữ trong CSS mới. Hướng dẫn được đọc từ skill đã cài Unslop, `.agents/skills/hallmark/` và `.agents/skills/design-taste-frontend/`.
