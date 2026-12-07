# AI Stock — bộ ảnh giao diện hiện có

- Repo: `D:\Graduate project\Graduate project`; web thật `http://127.0.0.1:5000` (Flask PID 30152).
- Git HEAD: `cd0f683ce7074e1d4b2401729d39cb8a8996c772`. Working tree không sạch: 65 mục modified, 158 mục untracked tại lúc đóng gói. Ảnh ghi nhận HEAD cộng các chỉnh sửa local có sẵn. Lượt này không sửa mã nguồn, CSS, template hay cấu hình; kiểm tra hash nguồn trước/sau không có sai khác.
- Chụp ngày **06/12/2026**, múi giờ Asia/Ho_Chi_Minh. Bắt đầu 2026-12-06T21:23:20.522578+07:00, đóng gói 2026-12-06T21:31:01+07:00.
- Trình duyệt **Microsoft Edge 158.0.4370.61**, Edge headless, zoom mặc định **100%**, device scale factor **1**, dark theme hiện có. Desktop **1440×900**, mobile **390×844**. Mobile là viewport hẹp của cùng trình duyệt, không giả lập một mẫu điện thoại riêng.
- PNG trực tiếp đúng một viewport; không ghép, resize, sửa chữ/màu/CSS hay giấu thanh cuộn. Chờ font, biểu đồ và dữ liệu. Ảnh phụ là khung hình sau khi cuộn/chuyển tab, không phải full-page thu nhỏ.

## Dữ liệu và trạng thái

- Phân tích chính: **PVD**, job `6102659202a041488b018a4a984c1783`, giá phiên **01/12/2026 = 16,95 nghìn đồng/cp**, kết quả lưu lúc **17:12:50 01/12/2026**. Cùng bản đã lưu cho hai viewport, không bấm chạy phân tích/làm mới.
- Quý **2026-Q3**, EPS TTM **2025-Q4–2026-Q3**; ngày giá **01/12/2026**, giá **16.950 đồng/cp**, nguồn giá FHSC, bổ sung từ BCTC đã đối chiếu. UI: P/E TTM ước tính **17,38 lần**, P/B **0,91 lần**, EPS TTM ước tính **975 đồng/cp**. Năm **2025**, FHSC: **15,17 / 0,94 / 1.868 đồng/cp**, giữ thông báo ngày giá FHSC chưa xác minh.
- Theo dõi 5 phiên PVD: **23/11/2026 → 01/12/2026**; điểm kỹ thuật **24,0 → 50,0**, chênh **+26,0 điểm**, tổng điểm **63,4**, tín hiệu **Theo dõi**.
- Danh sách 7 mã HPG, SSI, ACB, PVD, FRT, MWG, DGW; giá phiên **04/12/2026**; tín hiệu FRT/MWG/DGW cũ **20/11**. Bộ lọc dùng kết quả **HPG** đã lưu lúc **16:42:57 06/12/2026**, không chạy mới (các chip nhập mặc định phía trên không phải một lượt lọc mới). Danh mục: vị thế MBB. VNINDEX/VN30: phiên **04/12/2026**.
- Tin tức: 3 tin MBB đã lưu, kho RSS 1.050 tin; chụp nguyên cảnh báo một số nguồn lỗi. Cài đặt không hiện giá trị API key/token/tài khoản riêng nên không cần che ảnh.
- **Riêng ảnh Chat 12a/12b ở cả hai thư mục dùng SQLite sao tách biệt trên 5012, cùng mã nguồn**: API Chat được chuyển tới bản sao chứa đúng bản PVD trên, trang/static vẫn từ Flask 5000. Không có dữ liệu giả; việc tạo/gửi hội thoại không ghi vào DB chính. Bấm gợi ý RSI thật và nhận: RSI(14) **50,74**, giảm **2,68** từ **53,42** phiên 30/11. Ollama báo **chưa tìm thấy mô hình đã chọn**; câu trả lời là tra cứu trực tiếp, không chứng minh Qwen đã sinh câu trả lời.
- Không sửa dữ liệu thủ công. Trong lúc web hoạt động, cơ chế có sẵn vẫn ghi metadata: 24 dòng VNINDEX/VN30 chỉ đổi `captured_at` (OHLCV không đổi), trạng thái refresh và một lượt scheduler RSS. Bản phân tích, điểm, watchlist, vị thế và số dòng giá không đổi. Không xóa/khôi phục DB để che các ghi nhận vận hành này.

## Thao tác đối chiếu

- `desktop/15a → 15b → 15c`: không lọc mã, sắp xếp **Mã A–Z**, cuộn đến **scrollY=147 px** có PVD; bấm mã PVD rồi **← Danh sách theo dõi**. Ảnh cuối không tự cuộn lại hoặc đặt lại bộ lọc. Thực tế giữ được bộ lọc rỗng, sắp xếp và **147 px**.
- `mobile/14a` và `14b`: cùng **scrollY=348 px**, chỉ kéo ngang vùng bảng từ đầu tới cuối. Giữ nguyên việc cột mã không còn hiện ở mép cuối theo UI hiện tại.
- `mobile/09` và `09a`: biểu đồ cuộn ngang gốc, ảnh sau kéo đến phiên cuối; không bóp biểu đồ để ghép vào một ảnh.
- `mobile/13`: menu mở bằng nút điều hướng thật, phủ lên nội dung bằng backdrop hiện có.
- Đủ 8 trang và các trạng thái bổ sung yêu cầu. Giữ nguyên lỗi/cảnh báo thực tế; không đánh giá lại độ đúng tài chính hoặc chất lượng mô hình trong lượt ghi nhận UI này.

## Danh mục ảnh

Tên giống nhau trong hai thư mục là một cặp. Ảnh 01–08 ở đầu trang; các hậu tố thể hiện cuộn, đổi tab hoặc trạng thái bổ sung.

| PNG | Desktop | Mobile | Trang / trạng thái |
|---|:---:|:---:|---|
| `01-dashboard.png` | ✓ | ✓ | Tổng quan thị trường |
| `01a-dashboard-portfolio.png` | — | ✓ | Tổng quan · danh mục |
| `02-screener.png` | ✓ | ✓ | Bộ lọc cổ phiếu |
| `02a-screener-results.png` | — | ✓ | Bộ lọc · bảng kết quả |
| `03-analysis-overview.png` | ✓ | ✓ | Phân tích PVD · Tổng quan |
| `03a-analysis-overview-details.png` | — | ✓ | PVD · điểm và tổng quan |
| `04-watchlist.png` | ✓ | ✓ | Danh sách theo dõi |
| `05-portfolio.png` | ✓ | ✓ | Danh mục đầu tư |
| `06-reports.png` | ✓ | ✓ | Báo cáo & tín hiệu |
| `07-news.png` | ✓ | ✓ | Tin tức & cảm xúc |
| `07a-news-articles.png` | — | ✓ | Tin tức · bài đã lưu |
| `08-settings.png` | ✓ | ✓ | Cài đặt |
| `08a-settings-lower.png` | — | ✓ | Cài đặt · phần dưới |
| `09-analysis-technical.png` | ✓ | ✓ | PVD · Phân tích kỹ thuật |
| `09a-analysis-technical-last.png` | — | ✓ | PVD · Kỹ thuật · cuối biểu đồ |
| `10a-analysis-fundamental-quarter.png` | ✓ | ✓ | PVD · Cơ bản · Quý |
| `10a2-analysis-quarter-values.png` | — | ✓ | PVD · Quý · giá trị định giá |
| `10b-analysis-fundamental-year.png` | ✓ | ✓ | PVD · Cơ bản · Năm |
| `10b2-analysis-year-values.png` | — | ✓ | PVD · Năm · giá trị định giá |
| `11-analysis-five-sessions.png` | ✓ | ✓ | PVD · Theo dõi 5 phiên |
| `12a-chat-open.png` | ✓ | ✓ | PVD · Chat vừa mở |
| `12b-chat-answer.png` | ✓ | ✓ | PVD · Chat đã trả lời |
| `13-navigation-open.png` | — | ✓ | PVD · Menu điều hướng mobile |
| `14a-watchlist-first-columns.png` | — | ✓ | Theo dõi · cột đầu |
| `14b-watchlist-last-columns.png` | — | ✓ | Theo dõi · cột cuối |
| `15a-return-watchlist-before.png` | ✓ | — | Luồng quay lại · danh sách trước |
| `15b-return-analysis.png` | ✓ | — | Luồng quay lại · mở PVD |
| `15c-return-watchlist-after.png` | ✓ | — | Luồng quay lại · danh sách sau |

## Kiểm tra gói

**17 ảnh desktop + 25 ảnh mobile**. ZIP chỉ gồm README và các PNG, không có DB, checkpoint, log, cấu hình hay script chụp. Đã kiểm tra CRC, giải nén riêng, đối chiếu hash với ảnh gốc, kiểm tra kích thước PNG và mở giải mã toàn bộ ảnh bằng chính Edge.
