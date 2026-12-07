# AI Stock UI/UX V5 — ảnh nguyên gốc

Đóng gói: 2026-12-07T05:09:05+07:00 (Asia/Ho_Chi_Minh). HEAD: `cd0f683ce7074e1d4b2401729d39cb8a8996c772`; nhánh main, working tree có nhiều thay đổi local từ trước. Không commit/revert. Danh sách gốc và cuối lưu ở `_qa/git-status-before.txt`, `_qa/git-status-after.txt` ngoài ZIP.

ZIP chỉ gồm README và 100 PNG: mỗi phía V4/V5 có 21 desktop + 29 mobile. Viewport desktop 1440×900, mobile 390×844, zoom 100%, device scale factor 1; Edge Edg/158.0.4370.61, cùng browser profile thử nghiệm, giao diện tối, font hệ thống. Chụp trực tiếp CDP Page.captureScreenshot, không ghép, scale, vẽ lại hoặc che trạng thái lỗi. Ảnh chính là một viewport, các ảnh phụ chụp bằng cuộn trang.

## Môi trường và dữ liệu

- `before/`: V4 đang có trước khi sửa, render bằng Flask 5014 trên bản sao SQLite của dữ liệu ứng dụng. Không sửa DB người dùng để tạo ảnh.
- `after/`: Flask thật `http://127.0.0.1:5000`, khởi động lại bằng `run.ps1`; PID 16272; Python `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, Vnstock 6.0.1, vnstock-oapi 0.1.2. Trang vẫn dùng các route/JS/API hiện có.
- Riêng các API hội thoại được trình duyệt QA chuyển sang Flask 5014 dùng SQLite sao, tránh ghi hội thoại thử vào lịch sử người dùng. Câu trả lời là kết quả backend thật trên dữ liệu đã lưu, không giả lập văn bản trả lời; không gọi Qwen để có câu RSI.
- Bản PVD cố định job `6102659202a041488b018a4a984c1783`, giá 16,95 nghìn đồng/cp phiên 01/12/2026, so phiên 30/11: −250 đồng/cp (−1,45%). Chế độ Quý 2026-Q3: P/E TTM ước tính 17,38; P/B 0,91; EPS TTM ước tính 975. Năm FHSC 2025: 15,17 / 0,94 / 1.868. Không thay giá bằng mốc 16.200 đồng của ca tài chính cũ.
- Watchlist 7 mã, giá phiên 04/12/2026; FRT/MWG/DGW giữ tín hiệu cũ 20/11. Danh mục MBB giá trị 2.220, lỗ −180, giữ đơn vị nguồn. Bộ lọc dùng kết quả HPG đã lưu 06/12, không chạy lại nguồn chỉ để chụp ảnh.
- Ollama đang thiếu model đã chọn. RSS ở cả hai phía ghi nhận cập nhật thành công; scheduler có sẵn tiếp tục chạy trên main nên kho tin tăng 1.064→1.066 và thời điểm cập nhật thay đổi trong lúc kiểm tra. Ba bài danh mục MBB vẫn giữ nguyên. Không ép metadata RSS giống nhau bằng cách sửa DB hoặc tắt lịch chạy. Các ảnh không phải bằng chứng chạy live FHSC hay đánh giá PhoBERT.

## So sánh ảnh

`01`–`08` là đầu tám trang, `09`–`11` là các tab phân tích; `10a/10b` và mobile `10a2/10b2` cho Quý/Năm. `12a/12b` chat mở và trả lời; `13` menu mobile; `14a/14b` bảng mobile ở hai đầu ngang, cùng scrollY=348. `15a–15c` quay lại danh sách tự nhiên, không tự cuộn ảnh cuối. V5 giữ sort=“symbol”, filter rỗng, scrollY=132→132; V4 giữ 147→147. Chiều cao trang sau chỉnh khác nên hai lượt có tọa độ khả dụng khác nhau. Ca QA riêng xác nhận giữ 147→147 và giữ filter PVD.

Các ảnh `20a–20d` dùng chính scrollY tuyệt đối của V4 để đối chiếu không gian. Những ảnh chi tiết khác đặt vùng nội dung dưới topbar theo phần tử, nên scrollY có thể khác; bảng dưới ghi giá trị thật. Không tự sửa ảnh để ép trùng tọa độ.

| Ảnh trong desktop/ hoặc mobile/ | Trang/trạng thái | V4 scrollY D/M | V5 scrollY D/M |
|---|---|---|---|
| 01-dashboard.png | / | 0 / 0 | 0 / 0 |
| 02-screener.png | /screener | 0 / 0 | 0 / 0 |
| 03-analysis-overview.png | /analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview | 0 / 0 | 0 / 0 |
| 04-watchlist.png | /watchlist | 0 / 0 | 0 / 0 |
| 05-portfolio.png | /portfolio | 0 / 0 | 0 / 0 |
| 06-reports.png | /ai-reports | 0 / 0 | 0 / 0 |
| 07-news.png | /news | 0 / 0 | 0 / 0 |
| 08-settings.png | /settings | 0 / 0 | 0 / 0 |
| 09-analysis-technical.png | technical | 473 / 690 | 609 / 840 |
| 10a-analysis-fundamental-quarter.png | fundamental | 601 / 819 | 736 / 967 |
| 10b-analysis-fundamental-year.png | year | 601 / 819 | 736 / 967 |
| 11-analysis-five-sessions.png | monitor | 369 / 690 | 555 / 840 |
| 12a-chat-open.png | Chat open | 0 / 0 | 0 / 0 |
| 12b-chat-answer.png | Chat answer | 0 / 0 | 0 / 0 |
| 15a-return-watchlist-before.png | Return before | 147 / — | 132 / — |
| 15b-return-analysis.png | Return analysis | 0 / — | 0 / — |
| 15c-return-watchlist-after.png | Return after | 147 / — | 132 / — |
| 20a-technical-same-scroll.png | technical fixed scroll | 473 / 690 | 473 / 690 |
| 20b-quarter-same-scroll.png | fundamental fixed scroll | 601 / 819 | 601 / 819 |
| 20c-year-same-scroll.png | fundamental fixed scroll | 601 / 819 | 601 / 819 |
| 20d-monitor-same-scroll.png | monitor fixed scroll | 369 / 690 | 369 / 690 |
| 01a-dashboard-portfolio.png | / detail | — / 645 | — / 659 |
| 02a-screener-results.png | /screener detail | — / 52 | — / 128 |
| 03a-analysis-overview-details.png | /analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview detail | — / 395 | — / 482 |
| 07a-news-articles.png | /news detail | — / 264 | — / 313 |
| 08a-settings-lower.png | /settings detail | — / 435 | — / 635 |
| 09a-analysis-technical-last.png | technical all | — / 690 | — / 840 |
| 10a2-analysis-quarter-values.png | quarter values | — / 1005 | — / 1218 |
| 10b2-analysis-year-values.png | year values | — / 967 | — / 1166 |
| 13-navigation-open.png | Mobile menu | — / 0 | — / 0 |
| 14a-watchlist-first-columns.png | Watchlist first | — / 348 | — / 348 |
| 14b-watchlist-last-columns.png | Watchlist last | — / 348 | — / 348 |

## Kết quả và giới hạn

- 359 unittest đạt (124.361 giây); 48/48 trang×viewport đạt, 0 body overflow, 0 JS exception, 0 chữ hiển thị dưới 12px. Thêm 9/9 ca thao tác QA đạt; forced colors/reduced motion và ba trạng thái model được kiểm tra có kiểm soát.
- 48 tổ hợp: 8 trang × 1920×1080, 1440×900, 1280×720, 768×1024, 390×844, 360×800. Bộ ảnh ZIP tập trung hai kích thước nghiệm thu.
- Luồng chạy mới/finance lỗi/dedup/đổi mã dùng phát lại payload đã lưu trên DB QA, có log trong báo cáo; không tuyên bố xác minh lại nhà cung cấp. QA ghi 0 request nguồn ngoài; scheduler nền đang có trên Flask chính vẫn được giữ nguyên, không nằm trong số đếm này.
- Chưa thử bàn phím ảo/IME trên điện thoại vật lý. Không thay hàm vẽ để ép tỷ lệ vùng volume 22%; không thêm API để xác minh model resident hoặc dữ liệu mới. Header chat là chiều cao tối thiểu, tự giãn để không cắt trạng thái hiện có.

Báo cáo chi tiết trong repo: `docs/verification/ui-ux-v5/report.md`.
