# AI Stock — giao diện dark cyan

Đã triển khai trong ứng dụng Flask và xuất lại `netlify-preview/` ngày 22/11/2026.

## Thay đổi
- Khung chung: token màu theo mẫu, nút cyan chữ tối, trạng thái mint/coral/vàng, focus bàn phím, số đồng độ rộng.
- Sidebar: bốn nhóm Tổng quan / Nghiên cứu / Đầu tư / Công cụ, SVG nét đều, active theo route và hash. Escape trả focus, chọn mục trên mobile đóng menu.
- Tổng quan: VNINDEX nổi bật, VN30 cùng khối, biểu đồ dữ liệu đã lưu; danh mục bên cạnh; bảng cổ phiếu và tín hiệu cạnh nhau trên desktop. Không dùng điểm hoặc đường biểu đồ minh họa của ảnh.
- Phân tích: landing Ví dụ: ACB, chưa có dữ liệu thì ẩn dải điểm/tab; trạng thái tải ngoài vùng kết quả; cảm xúc tin là mục phụ mở được. Tải giá rồi tự tải tài chính giữ nguyên.
- Các trang khác dùng chung màu, nút, bảng và sidebar.
- Demo: nhãn Bản demo mở thông tin; chỉ có ở HTML xuất tĩnh. Adapter dữ liệu cục bộ giữ nguyên, không phụ thuộc localhost.

## File chính
`templates/base.html`, `templates/components/sidebar.html`, `templates/dashboard.html`, `templates/stock_analysis.html`, `static/css/cyan_workspace.css`, `static/js/dashboard_page.js`, `static/js/shell.js`, `static/js/analysis_page.js`.
Công cụ: `scripts/export_netlify_preview.py`, `scripts/verify_cyan_design.py`. Cập nhật hai kiểm tra placeholder và thao tác mở PhoBERT trong bài kiểm thử trình duyệt.

## Kiểm chứng
- Flask: 24 lượt xem (8 trang × 1440/1024/390), không tràn ngang. Tìm ACB, mở trực tiếp ACB/HPG, đổi tab, chạy/sắp xếp bộ lọc, giữ điều kiện nâng cao, sidebar Escape/hash, Chat AI đạt.
- Dữ liệu đối chiếu cố định: cùng responses.json trước/sau, ACB 19,60 ngày 20/11/2026, điểm cơ bản 65; HPG 77. Không ghi thao tác thử vào DB thật.
- Hồi quy: tự tải tài chính sau biểu đồ, chống request trùng, đổi ACB→HPG, lỗi/thử lại riêng tài chính, PhoBERT độc lập đạt.
- Unittest: 65 tests, OK (2,175 giây).
- Preview: 27 lượt xem (9 route × 3 kích thước), biểu đồ ACB/HPG, không request API ra mạng, không lỗi JavaScript hoặc tràn ngang.
- JavaScript syntax checks đạt.
- Ảnh: `docs/verification/cyan-design/`; diff của lượt này: `changes-this-task.diff`.

## Giới hạn
Không xác minh lại kết nối FHSC, inference PhoBERT hay Ollama thật trong lượt UI này. Trạng thái lỗi/tải và phản hồi được kiểm tra bằng fixture có nhãn. Chưa upload Netlify. Thư mục upload: `D:\Graduate project\Graduate project\netlify-preview`.

Unslop — Damir Sokolovsky, CC BY 4.0.
