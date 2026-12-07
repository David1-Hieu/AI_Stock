# AI Stock — UI/UX Refinement V4

Đóng gói: 2026-12-07T01:14:45+07:00 · Asia/Ho_Chi_Minh

Repo: `D:\Graduate project\Graduate project` · nhánh `main` · HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`. Working tree có 65 mục modified, 159 mục untracked, gồm các thay đổi local có sẵn. Không commit hoặc hoàn tác thay đổi của người dùng.

## Môi trường và dữ liệu

- Sau sửa: Flask thật `http://127.0.0.1:5000`, chạy lại bằng `run.ps1`, PID **34112**, Python `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, Vnstock **6.0.1**. Edge **158.0.4370.61**, dark theme, zoom 100%, device scale factor 1. Desktop **1440×900**, mobile **390×844**.
- Mã chính **PVD**, job `6102659202a041488b018a4a984c1783`, giá **16,95 nghìn đồng/cp phiên 01/12/2026**, so với 30/11 là **−250 đồng/cp (−1,45%)**. Quý **2026-Q3**, EPS TTM **2025-Q4–2026-Q3**: P/E **17,38**, P/B **0,91**, EPS TTM ước tính **975 đồng/cp**. Năm **2025** từ FHSC: **15,17 / 0,94 / 1.868 đồng/cp**, ngày giá FHSC chưa xác minh.
- Monitor PVD: **23/11 → 01/12/2026**; điểm kỹ thuật **24,0 → 50,0 (+26,0 điểm)**, tổng điểm **63,4**, tín hiệu **Theo dõi**. Watchlist có 7 mã, giá phiên **04/12/2026**; ngày tín hiệu riêng vẫn được giữ. Danh mục MBB và kết quả bộ lọc HPG đã lưu không bị thay bằng dữ liệu mẫu.
- **Before:** 30 khung chính được chụp lại ngày 07/12 trên Flask QA dùng bản sao SQLite trước chỉnh sửa; 12 khung phụ giữ nguyên byte từ ZIP 06/12 người dùng yêu cầu đối chiếu. 8 khung bổ sung cùng tọa độ được sao nguyên từ các khung trước ngày 07/12. Ghi nguồn từng ảnh trong bảng dưới.
- **After:** trang, CSS/JS và dữ liệu đọc từ Flask chính cổng 5000. Riêng **12a/12b Chat** ở hai viewport gửi API hội thoại sang Flask 5012 cùng mã nguồn, SQLite sao từ DB chính, để không thêm hội thoại demo vào DB người dùng. Câu hỏi gợi ý được bấm thật và trả lời từ bản phân tích đã lưu; không dữ liệu giả, không phải bằng chứng Qwen đã sinh câu trả lời.
- Ảnh PNG nguyên viewport, không resize/cắt ghép/chỉnh màu. 01–08 chụp đầu trang scrollY=0. Các khung chi tiết 09–12 ưu tiên cùng section ở khoảng 80 px dưới header; do chiều cao layout đổi nên scrollY tuyệt đối có thể khác. **20a–20d** là các cặp bổ sung dùng chính xác scrollY trước sửa ở mỗi viewport. Cặp bảng 14a/14b cùng scrollY **348 px**; luồng desktop 15a–15c giữ **147 px** trước/sau quay lại, không chỉnh cuộn sau khi về danh sách.

## Thay đổi nhìn thấy

- Một hệ token navy/cyan, số tabular, phân cấp chữ, focus và scrollbar; sidebar giữ bốn nhóm, trạng thái Ollama gọn. Header cùng trục, nút mobile lớn hơn.
- Phân tích: đưa lịch sử/metadata vào disclosure, giữ năm điểm, 2×2 thành phần mobile; Tổng quan ghi rõ P/E/ROE kỳ năm. Mobile mặc định 30 phiên gần nhất; 30/60/Tất cả là lựa chọn trên OHLCV đã tải, không gọi FHSC. Tab active tự vào vùng nhìn.
- Cơ bản chia định giá, sinh lời, cấu trúc vốn/thanh khoản, tăng trưởng, dòng tiền và BCTC; giữ nguyên kỳ, nhãn ước tính, dữ liệu năm, nguồn và phương pháp. Monitor giữ ba nhóm và hai mốc điểm.
- Watchlist tiếp tục dùng bảng so sánh và sticky cột mã. Lần kiểm tra mới trước sửa đã giữ được cột; V4 làm nền/lớp xếp chồng/cách vẽ viền ổn định hơn, không đổi sang card hoặc thay cơ chế lưu trạng thái.
- Bộ lọc tách “Mã chuẩn bị chạy” khỏi mã/thời điểm của “Kết quả đã tải”; chi tiết lần chạy có thể mở, cảnh báo một phần vẫn nổi bật. Tin có mô tả mở rộng; bộ lọc tin mặc định thu gọn. Chat thu câu hỏi gợi ý sau khi có hội thoại; Cài đặt giữ chi tiết kỹ thuật trong vùng mở rộng.

## Kiểm chứng và giới hạn

- **359 unittest đạt**, lệnh: `python -m unittest discover -s tests -p "test_*.py"` trong môi trường chuẩn; lượt cuối **114,601 giây**. Kiểm tra tĩnh cũ cấm mọi requestAnimationFrame đã được đổi thành kiểm tra đăng ký backend trực tiếp; các callback mới chỉ đặt vị trí chart/tabbar. Luồng vòng đời tác vụ được kiểm chứng thêm bằng request/job thực trong QA.
- **48 tổ hợp trang/viewport**: 8 trang × 1920×1080, 1440×900, 1280×720, 768×1024, 390×844, 360×800. Không lỗi JavaScript, không body tràn ngang. Đã thử tất cả tab, Quý/Năm, cột mã khi cuộn cuối, menu/thu gọn và vùng cuộn bảng. Ở 360×800, cần cuộn nhẹ để tới dòng kết quả đầu tiên; không giấu cột.
- **13 nhóm kiểm tra thao tác đạt**: bộ lọc/nhập mã/sắp xếp/kết quả một phần, giữ filter/sort/scroll khi quay lại, Chat/gợi ý/Tab/Escape, phân tích tiếp tục sau chuyển trang và F5, lỗi tài chính vẫn giữ biểu đồ/thử lại, PVD đang chạy không ghi đè ACB, trang chưa chọn mã, menu cửa sổ thấp và ba trạng thái kết nối/model.
- Các lượt **chạy mới** bộ lọc/phân tích, lỗi nguồn và đổi mã lúc chạy dùng **provider phát lại HPG/PVD đã lưu trong SQLite QA**, không phải lượt FHSC mới. Qua QA ghi nhận **0 lượt truy cập nguồn ngoài** khi xem trang/đổi tab/đổi khoảng biểu đồ/Chat; không thêm lời gọi nguồn trong code giao diện. Trên Flask chính chỉ mở kết quả lưu và đọc trạng thái, không bấm chạy lại hoặc cập nhật giá/RSS.
- Model Ollama được chọn **chưa có** trong môi trường thật; giữ cảnh báo này. Payload trạng thái hiện có chứng minh kết nối và model đã cài, chưa chứng minh model đang resident/nạp: UI ghi “trạng thái nạp chưa xác minh”, không giả báo đã nạp. Các câu tra cứu số liệu Chat vẫn trả lời trực tiếp. Chưa kiểm bàn phím IME trên điện thoại vật lý; đã kiểm viewport và truy cập ô nhập/nút gửi bằng bàn phím trình duyệt.
- Contrast kiểm theo token: chữ chính 14,23:1, chữ phụ 7,41:1, chữ nút cyan 10,22:1; màu tài chính tối thiểu 6,07:1 trên surface. Focus/forced-colors được giữ bằng CSS gốc. Các cảnh báo RSS hiện có không bị che; scheduler, công thức và checkpoint không chỉnh.
- ZIP chỉ có ảnh và README. Không có mã nguồn, DB, token, log hay trọng số. Kiểm CRC, giải nén, hash ảnh, kích thước và decode từng PNG bằng Edge sau đóng gói.

## Danh mục cặp ảnh

Mỗi đường dẫn dưới đây có trong cả `before/` và `after/`. Ảnh 20x dùng đúng tọa độ cuộn tuyệt đối; ảnh chi tiết chính dùng khung ưu tiên dễ đọc.

| Đường dẫn trong before/after | Nội dung | Nguồn before | ScrollY after |
|---|---|---|---|
| `desktop/01-dashboard.png` | Tổng quan thị trường | 07/12 · SQLite QA | 0 px |
| `desktop/02-screener.png` | Bộ lọc cổ phiếu | 07/12 · SQLite QA | 0 px |
| `desktop/03-analysis-overview.png` | Phân tích PVD · Tổng quan | 07/12 · SQLite QA | 0 px |
| `desktop/04-watchlist.png` | Danh sách theo dõi | 07/12 · SQLite QA | 0 px |
| `desktop/05-portfolio.png` | Danh mục đầu tư | 07/12 · SQLite QA | 0 px |
| `desktop/06-reports.png` | Báo cáo & tín hiệu | 07/12 · SQLite QA | 0 px |
| `desktop/07-news.png` | Tin tức & cảm xúc | 07/12 · SQLite QA | 0 px |
| `desktop/08-settings.png` | Cài đặt | 07/12 · SQLite QA | 0 px |
| `desktop/09-analysis-technical.png` | PVD · Phân tích kỹ thuật | 07/12 · SQLite QA | 473 px |
| `desktop/10a-analysis-fundamental-quarter.png` | PVD · Cơ bản · Quý | 07/12 · SQLite QA | 596 px |
| `desktop/10b-analysis-fundamental-year.png` | PVD · Cơ bản · Năm | 07/12 · SQLite QA | 596 px |
| `desktop/11-analysis-five-sessions.png` | PVD · Theo dõi 5 phiên | 07/12 · SQLite QA | 369 px |
| `desktop/12a-chat-open.png` | PVD · Chat vừa mở | 07/12 · SQLite QA | 0 px |
| `desktop/12b-chat-answer.png` | PVD · Chat đã trả lời | 07/12 · SQLite QA | 0 px |
| `desktop/15a-return-watchlist-before.png` | Luồng quay lại · danh sách trước | 06/12 · ZIP gốc | 147 px |
| `desktop/15b-return-analysis.png` | Luồng quay lại · mở PVD | 06/12 · ZIP gốc | 0 px |
| `desktop/15c-return-watchlist-after.png` | Luồng quay lại · danh sách sau | 06/12 · ZIP gốc | 147 px |
| `desktop/20a-technical-same-scroll.png` | PVD · technical | 07/12 · SQLite QA | 546 px |
| `desktop/20b-quarter-same-scroll.png` | PVD · fundamental | 07/12 · SQLite QA | 671 px |
| `desktop/20c-year-same-scroll.png` | PVD · fundamental | 07/12 · SQLite QA | 671 px |
| `desktop/20d-monitor-same-scroll.png` | PVD · monitor | 07/12 · SQLite QA | 369 px |
| `mobile/01-dashboard.png` | Tổng quan thị trường | 07/12 · SQLite QA | 0 px |
| `mobile/01a-dashboard-portfolio.png` | Tổng quan · danh mục | 06/12 · ZIP gốc | 650 px |
| `mobile/02-screener.png` | Bộ lọc cổ phiếu | 07/12 · SQLite QA | 0 px |
| `mobile/02a-screener-results.png` | Bộ lọc · bảng kết quả | 06/12 · ZIP gốc | 52 px |
| `mobile/03-analysis-overview.png` | Phân tích PVD · Tổng quan | 07/12 · SQLite QA | 0 px |
| `mobile/03a-analysis-overview-details.png` | PVD · điểm và tổng quan | 06/12 · ZIP gốc | 395 px |
| `mobile/04-watchlist.png` | Danh sách theo dõi | 07/12 · SQLite QA | 0 px |
| `mobile/05-portfolio.png` | Danh mục đầu tư | 07/12 · SQLite QA | 0 px |
| `mobile/06-reports.png` | Báo cáo & tín hiệu | 07/12 · SQLite QA | 0 px |
| `mobile/07-news.png` | Tin tức & cảm xúc | 07/12 · SQLite QA | 0 px |
| `mobile/07a-news-articles.png` | Tin tức · bài đã lưu | 06/12 · ZIP gốc | 289 px |
| `mobile/08-settings.png` | Cài đặt | 07/12 · SQLite QA | 0 px |
| `mobile/08a-settings-lower.png` | Cài đặt · phần dưới | 06/12 · ZIP gốc | 435 px |
| `mobile/09-analysis-technical.png` | PVD · Phân tích kỹ thuật | 07/12 · SQLite QA | 690 px |
| `mobile/09a-analysis-technical-last.png` | PVD · Kỹ thuật · tất cả dữ liệu đã tải | 06/12 · ZIP gốc | 690 px |
| `mobile/10a-analysis-fundamental-quarter.png` | PVD · Cơ bản · Quý | 07/12 · SQLite QA | 814 px |
| `mobile/10a2-analysis-quarter-values.png` | PVD · Quý · giá trị định giá | 06/12 · ZIP gốc | 1005 px |
| `mobile/10b-analysis-fundamental-year.png` | PVD · Cơ bản · Năm | 07/12 · SQLite QA | 814 px |
| `mobile/10b2-analysis-year-values.png` | PVD · Năm · giá trị định giá | 06/12 · ZIP gốc | 967 px |
| `mobile/11-analysis-five-sessions.png` | PVD · Theo dõi 5 phiên | 07/12 · SQLite QA | 1010 px |
| `mobile/12a-chat-open.png` | PVD · Chat vừa mở | 07/12 · SQLite QA | 0 px |
| `mobile/12b-chat-answer.png` | PVD · Chat đã trả lời | 07/12 · SQLite QA | 0 px |
| `mobile/13-navigation-open.png` | PVD · Menu điều hướng mobile | 06/12 · ZIP gốc | 0 px |
| `mobile/14a-watchlist-first-columns.png` | Theo dõi · cột đầu | 07/12 · SQLite QA | 348 px |
| `mobile/14b-watchlist-last-columns.png` | Theo dõi · cột cuối | 07/12 · SQLite QA | 348 px |
| `mobile/20a-technical-same-scroll.png` | PVD · technical | 07/12 · SQLite QA | 906 px |
| `mobile/20b-quarter-same-scroll.png` | PVD · fundamental | 07/12 · SQLite QA | 1032 px |
| `mobile/20c-year-same-scroll.png` | PVD · fundamental | 07/12 · SQLite QA | 1032 px |
| `mobile/20d-monitor-same-scroll.png` | PVD · monitor | 07/12 · SQLite QA | 906 px |
