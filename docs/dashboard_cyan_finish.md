# Hoàn thiện ba chi tiết Tổng quan

- Nhãn bốn nhóm sidebar: 13px/700, có đường chia 1px #29384A. Active: teal #143C47, vạch inset 3px #52D7EA, icon cyan, chữ 700. Giữ JS route/hash.
- Đo trước sửa trên local đã có cyan đúng. Ảnh người dùng gửi khớp theme cũ trong workspace.css: accent #8EBAFF, selection #243650; dashboard_overview.css từng đặt bảng một cột. Không đủ bằng chứng khẳng định trình duyệt người dùng bị cache. Thêm query phiên bản cho cyan_workspace.css, giữ stylesheet cuối cùng và khóa màu active/đường VNINDEX.
- Dùng container query: khi vùng nội dung sau sidebar >=960px, hai bảng 55:45; dưới ngưỡng xếp dọc. 1440px còn 1160px nội dung, khoảng trống giữa bảng 16px; 390px cuộn trong bảng.
- Kiểm tra Flask với DB tạm và payload đã ghi, không sửa dữ liệu thật. Cả Flask và preview tĩnh được kiểm tra 1440/1024/390, màu computed, tỷ lệ 55:45, mobile xếp dọc, không tràn ngang, route/hash chỉ active một mục, không lỗi JS.
- Màu computed: stroke và icon rgb(82,215,234); active rgb(20,60,71), vạch 3px.
- File sửa: static/css/cyan_workspace.css, templates/base.html; thêm scripts/verify_dashboard_cyan_finish.py và báo cáo này. Xuất lại netlify-preview/ bằng scripts/export_netlify_preview.py.
- Ảnh và số đo: docs/verification/cyan-finish/. Mở đối chiếu ảnh desktop Flask, mobile và desktop static sau sửa.
- Không gọi FHSC thật trong lượt CSS này. Chưa upload Netlify.
