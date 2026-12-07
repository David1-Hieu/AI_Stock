# Kiểm chứng AI Stock — 03/12/2026

## Kết quả của lượt chạy này

**39 ca người dùng: 36 đạt, 2 lỗi, 1 chưa kiểm được.** Tách riêng: **333 unittest đạt trong 111,968 giây** ở lượt cuối. Số ca người dùng không cộng số unittest hoặc35thao tác con của ma trận thanh cuộn.

Bản local bẩn trên HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, dấu vân tay209file nguồn `1290b1b40cc1a8ab`. [Manifest cuối](manifest-final.json) lưu đầy đủ SHA-256, runtime và kích thước ảnh; [manifest trước](manifest-before.json) ghi trạng thái ban đầu; [ledger máy đọc](api/case-ledger.json) khớp số trên. Giữ nguyên chỉnh sửa có sẵn, không reset/commit/nâng dependency.

Chatbot đã sửa và kiểm tra, có thể demo các luồng đạt dưới đây. **Chưa thể gọi toàn hệ thống hoàn tất**: còn lỗi nhất quán nhãn tín hiệu và điểm nhận xét ngoài phạm vi chatbot; chưa có tập test PhoBERT độc lập. HPG đã chạy FHSC thật thành công, không dùng replay để thay bằng chứng kết nối thật.

## Phiên bản, tiến trình và dữ liệu

| Mục | Giá trị đã xác minh |
|---|---|
| Repo thực tế | `D:\Graduate project\Graduate project`; workspace khai báo `Stock_project-main - Copy` không tồn tại |
| Khởi động | `pwsh -NoProfile -File "D:\Graduate project\Graduate project\run.ps1" -Port 5000`; QA dùng cùng script, `-Port 5012` |
| URL | Người dùng `http://127.0.0.1:5000`; QA `http://127.0.0.1:5012` |
| Python trong Flask | `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, Python3.12; Vnstock6.0.1, vnstock-oapi0.1.2 |
| SQLite chính | `data/stock_analyze.db`; 7mã theo dõi/1vị thế, toàn bộ hàng watchlist/holdings trước-sau giống nhau |
| SQLite QA | `docs/verification/system-audit/qa.sqlite`, tạo bằng SQLite backup; ca lỗi/đồng hồ dùng DB riêng cùng thư mục |
| Qwen cấu hình | `qwen3:4b-instruct-2507-q4_K_M`, digest `0edcdef34593…`, ctx4096, predict512,1generation đồng thời |
| Ollama sau kiểm tra | CLI `ollama.exe serve`, kho `D:\AIStock-Ollama\models`, `/api/tags` có đúng Qwen; không thay bằng GLM |
| PhoBERT | Checkpoint.pth local, config/tokenizer local, CPU khi đo, max_length256; nhãn0negative/1neutral/2positive |
| Scheduler QA | RSS tắt; controller giữ leader lock EOD để không tự gọi nguồn trong phép đo; kiểm tra lịch dùng DB/đồng hồ riêng |

[Runtime của chính tiến trình](manifest-final.json), [route inventory](api/routes.json), [controller QA](scripts/serve_qa.py). Runtime kiểm tra qua `/api/diagnostics/runtime`, không chỉ pip ở terminal khác. AGENTS.md đã được đọc; không chạy lại phần bootstrap nâng gói cho công việc UI/QA này. Stack Flask/Jinja/CSS/JS thuần không có frontend bundler cần build.

### Phân loại bằng chứng

- **Gọi thật**: HPG qua FHSC,7feed RSS,checkpoint PhoBERT và câu hỏi Qwen bài báo.
- **Thật đã lưu**: ACB, danh sách/giá/chỉ báo trong SQLite sao chép, dashboard/snapshot. Không gọi đây là dữ liệu vừa tải hoặc thời gian thực.
- **Phát lại**: PVD lịch sử dùng frame FHSC đã thu và bản ghi BCTC đã đối chiếu; bộ lọc dùng route/scorer thật với nguồn phát lại; ảnh trước dùng asset đã lưu.
- **Mô phỏng có kiểm soát**: lỗi nguồn, VN30 thiếu, đồng hồ scheduler, tín hiệu rỗng, thiếu điểm đầu. Không dùng để khẳng định nguồn thật hoạt động.

## Chatbot đã thay đổi

Tiêu đề “Trợ lý AI Stock”; một lời mở đầu phù hợp với trang/mã/bài báo; ô nhập “Nhập câu hỏi của bạn…”. Phần công khai nói người dùng còn làm được gì, tên Ollama/Qwen nằm trong chi tiết trạng thái. Câu tra cứu đưa số/ngày lên đầu, giữ đơn vị, nguồn,0 hợp lệ và null riêng.

Gợi ý sinh từ dữ liệu local qua `/api/chat/conversations/<id>/prompts`, không gọi Qwen/FHSC/RSS. Hiển thị2câu; câu hỏi theo dõi dùng **7ngày** đúng khả năng hiện có, không gắn nhãn5phiên sai nghĩa. Danh mục trống không gợi ý xếp hạng vị thế. Câu tiếp “Còn so với VN30?” ghim cùng mã/snapshot/hai ngày của lượt trước.

Đã sửa: phản hồi gợi ý đến muộn không ghi đè ngữ cảnh mới; bấm nhanh chỉ gửi1lượt; retry bài báo giữ câu hỏi; câu hỏi tiếp ghim source. Khi mở bản lịch sử còn tải chưa có contextID, chat báo đang đợi thay vì âm thầm đọc latest khác ngày. Lớp lời thoại mới phân biệt schema lookup/summary/monitor, tránh thay cả tóm tắt/điểm bằng một câu giá.

| File thay đổi trong lượt này | Nội dung |
|---|---|
| `services/chat_prompts.py` (mới) | Lời chào/gợi ý local, danh mục trống, ngữ cảnh đang tải |
| `agent/chat_language.py` (mới) | Trình bày số/ngày/câu trả lời tra cứu; bảo toàn dữ liệu |
| `templates/components/chatbot.html`, `static/css/chatbot.css` | Tiêu đề, placeholder, trạng thái/chi tiết, gợi ý desktop/mobile |
| `static/js/chatbot.js` | Gợi ý cùng luồng nhập tay, chống gửi đôi, cập nhật trang/mã/bài/chế độ |
| `static/js/shell.js` | Chỉ báo sẵn sàng khi có đúng model được chọn |
| `static/js/watchlist_page.js` | Phát event cập nhật gợi ý sau khi tải danh sách |
| `routes/features.py`, `services/chat_conversations.py` | Endpoint gợi ý, lớp lời thoại chung cho direct/deferred |
| `agent/global_chat.py` | Ghim dữ liệu đúng bản/lượt tiếp nối, nhận câu tin theo vị thế, guard chờ bản lịch sử |
| `agent/article_chat.py`, `agent/analysis_chat.py` | Chữ hiển thị và hướng dẫn câu trả lời ngắn |
| `tests/test_chat_prompts.py`, `tests/test_global_chat.py` | Hồi quy context,0/null,schema summary/monitor, đang tải |
| `docs/verification/system-audit/` | Scripts, API/log, ledger, ảnh và báo cáo |

Không thay công thức tài chính/điểm/YoY, checkpoint hoặc chế độ tiền xử lý, rate limit/phân trang FHSC hay dữ liệu cá nhân để làm ca thử đạt.

## Bảng kiểm thử người dùng

Mỗi hàng là một ca có kết quả riêng; các bước con không cộng thêm vào số39.

| ID / nhóm | Thao tác | Kỳ vọng | Kết quả quan sát | Trạng thái | Loại / bằng chứng |
|---|---|---|---|---|---|
| P01 · Danh mục | Thêm vị thế rồi sửa số lượng/giá vốn; tạo app mới đọc lại | Giữ đúng dữ liệu qua vòng đời ứng dụng | Thêm/sửa 25 cp, giá vốn19, đọc lại bằng Flask app mới còn nguyên | Đạt | API thật, DB QA · [Tệp](api/P01.json) |
| P02 · Danh mục | Nhập số lượng sai; xóa vị thế | 400 và danh mục trống hợp lệ | Số lượng sai bị400, xóa vị thế về danh mục trống | Đạt | API thật, DB QA · [Tệp](api/P02.json) |
| W01 · Theo dõi | Thêm SHS; đọc lại; xóa | Mã đúng, tác vụ cập nhật đăng ký ở backend | Thêm/đọc lại/xóa SHS; bootstrap queued, không lấy giá trong request | Đạt | API thật, DB QA · [Tệp](api/W01.json) |
| S01 · Bộ lọc | Chạy HPG/PVD/ZZZ qua route thật | Bảng từng phần; không đổi điểm giữa bộ lọc/phân tích | 2 mã hợp lệ giữ kết quả, ZZZ thiếu; điểm HPG bằng endpoint cùng kỳ | Đạt | Payload nguồn phát lại, route/scorer thật · [Tệp](api/S01.json) |
| S02 · Bộ lọc | Tất cả nguồn lỗi; nhập mã sai | Giữ kết quả cũ; không giả bảng rỗng thành thành công | Nguồn lỗi toàn bộ giữ file kết quả tốt, mã sai trả400 | Đạt | Lỗi nguồn mô phỏng · [Tệp](api/S02.json) |
| A02 · Phân tích | Nguồn lỗi xác thực lần đầu; Thử lại; hai lần bấm nhanh | Lượt mới vượt xác thực, job đang chạy được dùng chung | Retry có ID mới, bấm trùng cùng ID; hồ sơ gọi2 lần, kỹ thuật/cơ bản1 lần | Đạt | Nguồn mô phỏng, worker/API thật · [Tệp](api/A02.json) |
| M01 · Theo dõi 5 phiên | Đọc 6 giá chốt với chỉ số cùng hai ngày | TB5, biến động6 giá, RS đúng; thiếu VN30 không mất VNINDEX | TB103; lợi suất5%; RS VNINDEX2 điểm%; VN30 thiếu giữ null | Đạt | OHLCV mô phỏng · [Tệp](api/M01.json) |
| M02 · Theo dõi 5 phiên | Hai điểm bằng0 rồi bỏ mốc đầu | 0 là dữ liệu hợp lệ; thiếu lịch sử là null | Thay đổi0 điểm hợp lệ; thiếu mốc đầu trảnull kèm ngày thiếu | Đạt | Điểm/OHLCV mô phỏng · [Tệp](api/M02.json) |
| M03 · Báo cáo & tín hiệu | Bản ghi sau nửa đêm; không kích hoạt; lỗi bộ quy tắc | Tra theo ngày dữ liệu và phân biệt ba trạng thái | Ngày dữ liệu30/11 khớp bản tạo01/12; không kích hoạt và lỗi là hai trạng thái | Đạt | Bản ghi QA mô phỏng · [Tệp](api/M03.json) |
| E01 · Scheduler | Chạy 14:44/14:45/14:59/15:00; restart và ngày nghỉ | Đúng sàn, một mã nhiều danh sách không tải trùng | 14:45 HOSE;15:00 HNX/UPCOM và đối soát HOSE; union chống trùng; restart/nghỉ không gọi thêm | Đạt | Đồng hồ/lịch/nguồn mô phỏng · [Tệp](api/E01.json) |
| E02 · Scheduler | Khởi động sau giờ; nguồn trả phiên cũ rồi trả phiên mới | Không gắn ngày mới cho giá cũ; thử lại có trạng thái | Khởi động14:50 xử lý bùHOSE; nguồn phiên cũ chờ, phiên mới hoàn tất | Đạt | Đồng hồ/nguồn mô phỏng · [Tệp](api/E02.json) |
| N02 · RSS/PhoBERT | Một bài gắn HPG/PVD; URL tracking trùng; suy luận lỗi | Chống trùng URL, nhiều mã, tin vẫn hiển thị | Một URL chuẩn gắn2mã; cập nhật lại không sinh trùng; model lỗi vẫn hiện tin | Đạt | RSS/model mô phỏng · [Tệp](api/N02.json) |
| N03 · RSS/PhoBERT | Nguồn RSS timeout sau khi đã có tin | Giữ tin và phân biệt lỗi nguồn | RSS timeout giữ một bài gắn hai mã đã lưu | Đạt | Nguồn mô phỏng · [Tệp](api/N03.json) |
| C03 · Chat AI | Hỏi kỳ số liệu khi chỉ có mô tả RSS | Giữ đúng mức đọc và nguồn của bài | Câu trả lời ghi rõ chỉ dựa mô tả RSS, không giả đã đọc thân bài | Đạt | RSS/model mô phỏng · [Tệp](api/C03.json) |
| S03 · Bộ lọc | Nhập3mã, bấm chạy, lọc đạt điều kiện, sắp xếp/đặt lại | Giữ mã hợp lệ, hiển thị lỗi từng mã, bộ lọc làm việc trên kết quả | 3 dòng, ZZZ bị loại khi bật lọc, nút chạy thoát trạng thái bận | Đạt | UI Flask, response từ route/scorer phát lại · [Tệp](images/02b-bo-loc-tung-phan-qa.png) |
| S04 · Bộ lọc | Thêm HPG từ dòng kết quả vào Theo dõi | POST thành công và mã xuất hiện đúng1lần | Mã xuất hiện ở GETwatchlist trên DB QA | Đạt | UI thật / QA DB · [Tệp](api/ui-mutations.json) |
| W02 · Theo dõi | Thêm SHS, F5, xóa qua nút trên dòng | Giữ mã sau F5; xóa đúng mã | Thêm/đọc lại/xóa đạt; mã thiếu giá hiển thị chưa có | Đạt | UI thật / QA DB · [Tệp](api/ui-mutations.json) |
| P03 · Danh mục | Thêm/sửa HPG qua form, F5, kiểm tra lãi lỗ, xóa | Số lượng/giá vốn/P&L khớp phép tính; không nhầm vị thế | 25cp ×(giá−18,5), đọc lại đúng rồi xóa | Đạt | UI thật / QA DB · [Tệp](images/08b-danh-muc-sua-vi-the-qa.png) |
| W03 · Theo dõi | Nguồn/API503 lúc mở trang rồi bấm Thử lại | Thông báo lỗi rõ, thử lại phục hồi bảng | Có lỗi tải rồi phục hồi7mã, không giả giá0 | Đạt | HTTP mô phỏng trên UI Flask · [Tệp](api/ui-mutations.json) |
| M04 · Báo cáo & tín hiệu | Hiển thị bản ghi success=true, signals=[], không có system_action | Không có tín hiệu kích hoạt, khớp monitor.signal_status=no_trigger | UI hiển thị Theo dõi do fallback x.action mặc định WATCH ở database.save_recommendation | Lỗi | Bản ghi tạo bởi helper SQLite thật trên DB QA, phát lại JSON lên UI · [Tệp](images/90-loi-nhan-tin-hieu-khong-kich-hoat.png) |
| D01 · Tổng quan | Mở dashboard đã lưu | Ngày, đơn vị, chỉ số và danh mục đúng | VNINDEX 1.669,74; VN30 1.772,48 ngày 02/12, cùng vùng nhìn với lãi/lỗ | Đạt | Thật đã lưu · [Tệp](images/01-tong-quan-desktop.png) |
| D02 · Tổng quan | Phát lại dashboard thiếu VN30 | Giữ null; chỉ số khác vẫn hiện | VN30 —; VNINDEX vẫn 1.669,74; không NaN | Đạt | Mô phỏng thiếu trường trên UI · [Tệp](api/final-ui-checks.json) |
| A01 · Phân tích | Bấm HPG; rời trang khi BCTC đang chạy; quay lại/F5/hai tab | Giá trước; worker tiếp tục; cùng job | 202 sau 0,635s; giá 12,172s; complete 96,030s; 51 HTTP FHSC; cùng ID | Đạt | FHSC thật / Flask QA qua run.ps1 · [Tệp](api/hpg-live.json) |
| F01 · BCTC/định giá | Phát lại PVD lịch sử, chuyển Quý/Năm | Đúng mốc và YoY, không đổi số năm | EPS 975,424…; PE 16,608…; PB 0,87444…; YoY 25,01/-70,5; năm giữ 15,17/0,94/1.868 | Đạt | Frame FHSC phát lại + BCTC đã đối chiếu · [Tệp](api/pvd-replay-trace.json) |
| F02 · BCTC/định giá | Đọc JSON và UI HPG vừa hoàn tất | Kỳ/nguồn/ước tính khớp | Giá 20.100đ ngày03/12; EPS ước tính3.250,80668, UI3.251; PE6,18/PB1,14; điểm77 | Đạt | Giá/BCTC FHSC thật + bản ghi định giá đã đối chiếu · [Tệp](images/04b-dinh-gia-hpg-live.png) |
| F03 · BCTC ngân hàng | Mở ACB đã lưu, kiểm tra đầu vào thiếu | Không điền số năm vào ô quý; null có lý do | Quý N/A thiếu cơ sở/CP cuối kỳ; ROE17,5577% năm2025; điểm65 đánh giá một phần; NIM/CIR/LDR/growth null | Đạt | Thật đã lưu, không gọi mới · [Tệp](api/acb-saved.json) |
| F04 · Nhất quán điểm | Mở Tổng quan PVD cùng job | Nhận xét khớp bộ điểm đang dùng | Dải điểm dùng scoring.components.fundamental.score=51; nhận xét dùng fundamental.score.summary_vi=28/100 | Lỗi | Cùng JSON phát lại / UI thật · [Tệp](images/91-loi-hai-diem-co-ban-pvd.png) |
| N01 · RSS | Cập nhật feed thật hai lần | Một lần/feed/lượt; chống trùng | 7 feed đều200/retry0; 300bài/lượt; mới1 rồi0, matched3, analyzed0 | Đạt | RSS HTTP thật, kho QA · [Tệp](api/rss-live-2.json) |
| N04 · PhoBERT | Ba tiêu đề và đầu vào rỗng | Checkpoint thật; nhãn và lỗi rỗng đúng | Tích cực/Trung tính/Tiêu cực; rỗng400; UI có kết quả | Đạt | Checkpoint thật, mẫu minh họa · [Tệp](api/phobert-real.json) |
| N05 · Đánh giá model | Tìm test độc lập gắn checkpoint | Có n/macro-F1 khi đủ căn cứ | Chỉ thấy hai notebook, train đọc final_dataset.csv nhưng file không có; chưa đủ để tính macro-F1 | Chưa kiểm được | Kiểm tra file · [Tệp](api/dataset-audit.json) |
| C01 · Chat AI | Mở/bấm gợi ý PVD; Enter VN30; xem mobile | Đúng1turn, giữ mã/kỳ, không gọi nguồn/model | Bấm1turn; Enter giữ13/11–20/11; 0FHSC/0Ollama; mobile có câu hỏi/nút | Đạt | PVD phát lại đã lưu / browser thật · [Tệp](api/ui-screens-chat.json) |
| C02 · Chat AI | Tắt Ollama; hỏi giá/RSI, hỏi tiếp VN30/HPG; xem bản cũ/mới | Tra cứu vẫn chạy, tách ngày | RSI20/11=37,50; mới nhất02/12=50,20; HPG đúng mã; các lượt0FHSC/0Ollama | Đạt | Giá thật đã lưu; dừng Ollama thật · [Tệp](api/offline-chat.json) |
| C04 · Chat bài báo | Hỏi bài100tỷ rồi đổi bài khi chờ | Phản hồi giữ đúng lượt/bài | Qwen13,625s:100tỷ là vốn điều lệ; đổi bài1 không gán phản hồi bài11 sang bài1;0FHSC/1Ollama | Đạt | Bài thật đã lưu; Qwen thật, cache tách riêng · [Tệp](api/chat-article-real.json) |
| C05 · Chat AI lỗi | Hỏi tự do khi Ollama đã dừng | Lỗi dễ hiểu, thử lại được, giữ tin | retryable=true;0FHSC/1HTTP Ollama lỗi/0generation; RSS vẫn còn | Đạt | Ollama tắt thật · [Tệp](api/offline-chat.json) |
| C06 · Chat đang tải | Giữ GETjob lịch sử, hỏi RSI phiên này | Không rơi sang dữ liệu latest khác ngày | data_pending=true; báo đợi bản PVD;0FHSC/0Ollama; sau đó tải cùng job | Đạt | Độ trễ mạng mô phỏng / backend thật · [Tệp](api/final-ui-checks.json) |
| C07 · Chat Quý/Năm | Hỏi PE/PB/EPS rồi chuyển Năm hỏi lại | Khớp UI, kỳ, phương pháp | Quý16,61/0,87/975 ước tính; Năm15,17/0,94/1.868;0FHSC/0Ollama | Đạt | Job lịch sử phát lại đã lưu · [Tệp](api/final-ui-checks.json) |
| C08 · Chat thao tác | Bấm gợi ý hai lần cùng event loop | Một POST/một lượt | Đúng1POST và1turn mới | Đạt | Browser thật / DB QA · [Tệp](api/final-ui-checks.json) |
| U01 · Giao diện/vận hành | 1440/1024/390/desktop thấp;1/40dòng; phím/kéo/vuốt/forced-colors | Không tràn trang/mất cột; cuộn đúng vùng | 35 kiểm tra đạt; drag296px/touch185px; JSerrors=[]; forced-colors auto | Đạt | UI thật, dòng nhân bản chỉ cho layout · [Tệp](api/scrollbars-final.json) |
| U02 · Giao diện/vận hành | Mở các màn hình, chụp cùng Edge/zoom | Không lỗiJS/tràn ngang ở bộ màn hình chụp | 14ảnh lượt chính, thêm ảnh focus;1440×900/390×844,zoom1; pageerrors=[] | Đạt | UI Flask, nguồn theo từng ảnh · [Tệp](api/ui-screens-chat.json) |

## Số đo và cách tách request

| Luồng | Kết quả đo | Điều kiện / giới hạn |
|---|---|---|
| HPG nhận tác vụ | HTTP202 sau0,635s | POSTjob từ browser, FlaskQA qua run.ps1 |
| HPG giá/biểu đồ |12,172s | Chờ DOM giá; ảnh03 ghi BCTC còn chạy |
| HPG hoàn tất |96,030s,51HTTP FHSC | BCTC tải mới; hồ sơ có thể warm từ lượt trước, không gọi là cache lạnh toàn hệ thống |
| Gợi ý/tra cứu local |0FHSC/0Ollama | Counter theo lượt; status model của shell tách khỏi generation |
| Tắt Ollama:8lượt local/cache |0,186–0,581s/lượt quan sát | Bao gồm số liệu/danh mục/RSS đã lưu và summarycache |
| Câu tự do khi Ollama tắt |4,129s;1HTTP lỗi/0generation | retryable,0FHSC |
| Hỏi bài100tỷ/Qwen thật |13,625s;1HTTP/1generation | cache_hit=false; summarycùng bài trảcache được ghi riêng |
| PhoBERT CPU |58,454s nạp đầu;0,104/0,151s hai mẫu sau | Không suy macro-F1 từ3mẫu minh họa |
| RSS lượt1/lượt2 |7,320s/6,451s | Mỗi lượt7HTTP/7feed,retry0,300bài |
| Unittest cuối |333đạt/111,968s | Số mới của bản cuối, không lấy báo cáo cũ |

[HPG](api/hpg-live.json), [trạng thái job](api/hpg-live-progress.json), [log đo](logs/hpg-live.log), [chat offline](api/offline-chat.json), [Qwen](api/chat-article-real.json), [PhoBERT](api/phobert-real.json), [RSS1](api/rss-live-1.json), [RSS2](api/rss-live-2.json).

QA không có scheduler tự gọi FHSC trong phép đo; chat đếm theo ContextVar riêng lượt. Không đổi limiter0,6request/s hoặc thêm cache BCTC giữa request. F5/quay lại dùng SQLitejob, không tạo phân tích thứ hai. Health/status shell không được gọi là một lượt Qwen trả lời.

## Đối chiếu PVD: đầu vào → JSON → UI → chat

Đây là **phát lại frame đã thu**, không tải lại BCTC/FHSC cho ca lịch sử. [Script](scripts/replay_pvd.py) đi qua endpoint thật `GET /api/analysis-data/PVD?chart_days=90`, thay gateway frame bằng fixture; [trace](api/pvd-replay-trace.json) ghi helper calls. Kết quả lưu thành jobQA `audit-pvd-20261120` rồi UI đọc `/api/analysis-jobs/<id>`; không thay riêng JSON frontend để tạo số mong muốn.

| Đầu vào/chỉ tiêu | Nguồn/kỳ | Số gốc/công thức | Hiển thị |
|---|---|---|---|
| LNST mẹ FY2025 | BCTC kiểm toán,dòng61,trang9 |1.038.634.292.340đ | Đầu vào evidence |
| LNST mẹ9T2025 | Cột so sánh BCTC hợp nhấtQ3/2026,trang35 |673.813.308.238đ | Trừ khỏi FY2025 |
| LNST mẹ9T2026 | Cùng BCTCQ3/2026,trang35 |540.121.229.775đ | Cộng vào TTM |
| LNST mẹTTM | FY2025−9T2025+9T2026 |904.942.213.877đ,Q4/2025–Q3/2026 | Không gọi là EPS cơ bản đã kiểm toán |
| CP cuối kỳ | V.18(d),trang55,30/09/2026 |928.158.191phát hành−416.000quỹ=927.742.191cp | Không phải số bình quân |
| EPS TTM ước tính | LNST mẹTTM/CP cuối kỳ |975,4242317055515đ/cp | UI975đ/cp; mốc975,42 là làm tròn2số; giữ nhãn ước tính |
| Giá | Frame FHSC đã thu,20/11/2026 |16,2nghìn=16.200đ/cp | Ngày riêng; giờ chốt/điều chỉnh chưa xác minh |
| P/E TTM ước tính |16.200/EPS chưa làm tròn |16,60815824892307lần |16,61lần |
| VCSH mã400 | BCTCQ3/2026,trang34 |17.475.076.995.110đ | Số đã sửa chép, không trừ cổ phiếu quỹ hai lần |
| Lợi ích không kiểm soát | Mã429,cùng bảng |287.687.462.290đ | Vốn mẹ17.187.389.532.820đ |
| BVPS | Vốn mẹ/927.742.191 |18.526,04063882657đ/cp | Dùng giá trị chưa làm tròn |
| P/B |16.200/BVPS |0,8744448053324632lần |0,87lần |
| YoY doanh thu/LNST toàn DN |2026Q3so2025Q3,frameKQKD |25,01%/−70,5% |25,0%/−70,5%; không thay LNST toàn DN bằng LNST mẹ |
| Năm2025 FHSC | Bản ghi tỷ số năm giữ nguyên |PE15,17/PB0,94/EPS1.868,45 |15,17/0,94/1.868; ngày giá FHSC chưa xác minh |

[JSON](api/pvd-historical-replay.json), [đầu vào + URL tài liệu gốc/trang](fixtures/pvd-reviewed-inputs.json), [UI/chat Quý–Năm](api/final-ui-checks.json). Nhánh Quý chỉ phục vụ nhóm hiển thị; điểm số giữ hợp đồng cũ. Không kết luận EPS FHSC năm, EPS cơ bản kiểm toán và EPS TTMước tính là cùng định nghĩa.

**HPG:** giá FHSC vừa tải20.100đ/cp,03/12/2026; parser/BCTC vừa chạy thật. EPS/BVPS còn dùng nguồn “Bổ sung từ BCTC đã đối chiếu”, không phải toàn bộ đầu vào do API tự cung cấp. EPSước tính3.250,806682912722đ/cp, UI3.251; PE6,18/PB1,14; cơ bản77/tổng65,12. [JSON](api/hpg-live-job.json) có numerator/equity/shares/source, ghi phát hành thêm767.498.665cp.

**ACB:** bản thật đã lưu, không gọi mới trong lượt này. Tỷ số ngân hàng năm2025:PE7,890057/ROE17,5577% (đầu vào/đầu ra cùngpercent); điểm65/đánh giá một phần. Ô tự tính quýN/A thiếu xác nhận hợp nhất/quý riêng/CPcuối kỳ. NIM/CIR/LDR/growthnull kèm`metric_requirements`và`missing_reasons`, không thay0. [JSON](api/acb-saved.json).

**Theo dõi5phiên HPG:** giá/RSI mới ở03/12 nhưng monitor dùng phiên đóng xác nhận02/12, hai mốc25/11→02/12. UI ghi riêng:TB5=19,98nghìn,lợi suất0,00%,RSVNINDEX1,05điểm phần trăm,RSVN300,34điểm phần trăm,kỹ thuật24→24=0,0điểm,tổng65,1thuộc02/12. Không gắn tất cả vào03/12 hoặc gọi nến chưa được nguồn xác nhận là đã chốt. [Ảnh](images/06-theo-doi-5-phien-hpg.png).

## RSS và PhoBERT

Bảy feed đều HTTP200:2CafeF,2Vietstock,2VnEconomy,1VnExpress; mỗi feed1request/lượt. Lượt1mới1/299URLtrùng; lượt2mới0/300URLtrùng. Ba tin gắn vị thế hiện có nhưng không có tiêu đề phù hợp mới cần phân loại nên`analyzed=0`; không khẳng định lượt RSS này đã chạy model trên tin mới. N02/N03 tách riêng các ca2ticker/URLtrùng/modellỗi/nguồnlỗi.

Checkpoint thật `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`, SHA-256`1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`. `clean_text_v1`, `word_segmentation=false` theo cấu hình/metadata; không tự bật underthesea khi chưa xác nhận dữ liệu train. Modelversion`c262071112214de779b1223c4f5d1131097e9e6ca999a2207a8cf96f744cb391`. Ba mẫu lần lượt Tích cực/Trung tính/Tiêu cực chỉ xác minh suy luận, không phải độ chính xác3/3 hoặc macro-F1.

## Ba đoạn hỏi–đáp thực tế

1. **PVD ·20/11/2026 ·Quý:** “P/E, P/B và EPS của PVD ở bản đang xem?” → “EPS TTM ước tính975đồng/cp, cửa sổ2025-Q4–2026-Q3… P/E TTM ước tính16,61lần; P/B0,87lần, ngày giá2026-11-20…” Có công thức và link nguồn;0FHSC/0Ollama. [Nguyên văn](api/final-ui-checks.json).
2. **PVD ·25/11–02/12/2026 ·Ollama tắt thật:** “Trong5phiên có vượt VN30không?” → “PVD có lợi suất+6,29%; VN30−0,34%, PVD vượt VN306,63điểm phần trăm.”0FHSC/0Ollama. [Nguyên văn](api/offline-chat.json).
3. **Bài HPG100tỷ ·Vietstock01/12/2026:** hỏi số100tỷ riêngquýhaylũykế → “Con số100tỷ trong bài… không phải doanh thu hay lợi nhuận của quýIIIhaylũykế9tháng… là vốn điều lệ của công ty mới…”0FHSC/1HTTP/1generation; Qwen thật, không phải mẫu. [Nguyên văn và source](api/chat-article-real.json).

## Lỗi và giới hạn còn lại

| Mã | Mức | Nguyên nhân đã xác minh / tái hiện | Ảnh hưởng |
|---|---|---|---|
| M04 | P2 | `save_recommendation(success=true,signals=[])`thiếu`system_action`;`database/__init__.py:379`mặc địnhWATCH;`static/js/reports_page.js:6`fallback`p.system_action||x.action` | Monitor biếtno_trigger nhưng Reports ghiTheo dõi. Cần diễn giải trạng thái trước fallback, chưa sửa trong lượt chatbot |
| F04 | P2 | PVD cùngjob: dảiđiểm đọc`scoring.components.fundamental`=51;`analysis_page.js:437,449`đọc`fundamental.score.summary_vi`legacy=28 | Hai điểm trong một màn hình dễ gây hiểu sai; cần dùng cùng bộ điểm/ghi rõ phiên bản trong công việc riêng |
| O01 | Vận hành phiên này đã xử lý | TrayOllama dùng khoC cóGLM, không cóQwen đã chọn, dù UserenvtrỏD; đang phục vụCLI vớienvD | Đã xác minhQwen/tags/generationthật. Nếu mở lại traycũ, phải chọn modeldirectoryD; chưa xác nhận cấu hìnhGUI đã lưu bền |
| N05 | Chưa đủ bằng chứng | Không có test độc lập có nhãn gắncheckpoint trongmodel_prepare | Chỉ xác minh suy luận, chưa báo macro-F1 |
| ACBquý | Giới hạn được hiển thị đúng | Thiếu cơ sở vàCPcuối kỳ cho tự tính | N/A có lý do, không phải lỗi model và không điền tỷ số năm |

Giữ nguyên limiter/phân trang/cache tài chính; chưa tối ưu bằng cơ chế lưu nguồn mới khi điều khoản chưa rõ. Các lỗi setup/assert của harness ban đầu không được cộng thành lỗi sản phẩm; ledger chỉ lấy ca cuối đã tái hiện được.

Bằng chứng mở lại đủ tám trang trên đúng cổng5000 và chatbot mới: [main smoke](api/final-main-smoke.json). Sau kiểm tra đã tắt riêng FlaskQA5012; giữ Flask5000 và CLIQwen đúng khoD sẵn sàng. [Trạng thái bàn giao](api/handback.json) ghi PID/runtime, xác nhận dữ liệu cá nhân nguyên vẹn và kiểm tra không có khóaFHSC trong tệp minh chứng.

## Lệnh kiểm chứng

```powershell
cd 'D:\Graduate project\Graduate project'
.\run.ps1
# Mở http://127.0.0.1:5000
& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest discover -s tests -q
```

[Log unittest cuối](logs/unittest-full-final.log):333test/111,968s/OK; [chat mục tiêu](logs/chat-final-tests.log):38test/23,624s/OK. `node --check` chạy cho các JS đổi. [35thao tác cuộn](api/scrollbars-final.json), [không pageerror](api/ui-screens-chat.json), [context/doubleclick](api/final-ui-checks.json).

Playwright QA của phiên này ở`C:\Users\ASUS-PRO\AppData\Local\Temp\ai-stock-browser-qa`; script cần đặtPYTHONPATHtới đó. `serve_qa.py`thiết lậpSQLite/leaderlockvàchạy`run.ps1 -Port5012`. Các scriptmutationchỉ chạyDBQA; muốn tái chạyapi_flows.py từđầu cầnDBfixturemới vì tênDBtrongscriptcốđịnh, không dùngDBchính.

## Ảnh minh chứng

MicrosoftEdgeChromium,theme cyan,zoom100%,deviceScale1; desktop1440×900,mobile390×844. Cặp trước/sau cùngpayloadthậtđãlưu,cùngscroll0vàkhungchat. Ảnhtrước dựng từassetnguyênbảnđãarchivetrước sửa, không chỉnhpixel; ảnhgốcngaytrước sửa được giữ riêng nhưng cóplaceholdernên không dùng cho cặp so sánh dữ liệu. [Metadata/SHA](manifest-final.json).

Đã mở ảnh để rà lại. Ảnhfocus được chụp bổ sung khi phát hiện chart/địnhgiá bị cắt; Danh mục được chụp lại sau khi bảng thực sự có vị thế. Request/chốngtrùng/độchínhxácmodel dùngJSON/log, không suy từảnh.


![00-chatbot-truoc-original.png](images/00-chatbot-truoc-original.png)

Ảnh chụp gốc trước chỉnh còn tải, lưu để truy xuất, không dùng làm cặp so sánh dữ liệu.


![00-chatbot-truoc-tong-quan.png](images/00-chatbot-truoc-tong-quan.png)

Asset trước sửa trên cùng dashboard: lời dài, gợi ý “mã này” khi chưa chọn mã.


![00-chatbot-sau-tong-quan.png](images/00-chatbot-sau-tong-quan.png)

Cùng trang/data/scroll/khungchat: một lời chào, hai gợi ý phù hợp, trạng thái dễ hiểu.


![01-tong-quan-desktop.png](images/01-tong-quan-desktop.png)

VNINDEX/VN30 ngày02/12 và giá trị/lãi lỗ danh mục cùng vùng nhìn.


![02-bo-loc-desktop.png](images/02-bo-loc-desktop.png)

HPG từ kết quả gần nhất đã lưu, bảng/bộlọc sát nhau; không phải lượt nguồn mới.


![02b-bo-loc-tung-phan-qa.png](images/02b-bo-loc-tung-phan-qa.png)

Response scorerphát lại cho HPG/PVD/ZZZ: hai mã có điểm, một mã thiếu dữ liệu.


![03-ky-thuat-hpg-gia-truoc.png](images/03-ky-thuat-hpg-gia-truoc.png)

LượtFHSCthật: giá hiện khi BCTC còn chạy, tăngphiên+0,25% tách xu hướngGiảm.


![03b-ky-thuat-hpg-bieu-do.png](images/03b-ky-thuat-hpg-bieu-do.png)

Ảnhfocus trọn biểu đồ nến/khối lượng/RSI HPG từ dữ liệu live đã lưu.


![04-bctc-hpg-live.png](images/04-bctc-hpg-live.png)

Quay lại HPG cùngjob hoàn tất, cơ bản77/tổng65,1.


![04b-dinh-gia-hpg-live.png](images/04b-dinh-gia-hpg-live.png)

Giá03/12 và BCTCđãđốichiếu cho EPSước tính3.251/P/E6,18/PB1,14.


![05-bctc-pvd-quy.png](images/05-bctc-pvd-quy.png)

PVDphát lại:Q3/2026,giá20/11,EPSước tính975/PE16,61/PB0,87.


![05b-bctc-pvd-nam.png](images/05b-bctc-pvd-nam.png)

Năm2025 giữ FHSC15,17/0,94/1.868, ngày giá chưa xác minh.


![05c-bctc-acb-ngan-hang.png](images/05c-bctc-acb-ngan-hang.png)

ACBquýN/A do thiếu đầu vào; ROE17,6%/điểm65 và NIM/CIR/LDR không thành0.


![05d-pvd-yoy-quy.png](images/05d-pvd-yoy-quy.png)

PVDphát lại hiện RevenueYoY25,0%/ProfitYoY−70,5% cùngQ3/2026.


![06-theo-doi-5-phien-hpg.png](images/06-theo-doi-5-phien-hpg.png)

HPG25/11→02/12,RS hai chỉ số,kỹ thuật24→24=0,0điểm và ngày tín hiệu riêng.


![07-danh-sach-theo-doi.png](images/07-danh-sach-theo-doi.png)

Ngày giá, điểm và tín hiệu riêng, không gắn ngày mới cho snapshotcũ.


![08-danh-muc.png](images/08-danh-muc.png)

Danh mụcQA đã tải:120MBB,giávốn20,giá18,55ngày02/12,lỗ7,25%.


![08b-danh-muc-sua-vi-the-qa.png](images/08b-danh-muc-sua-vi-the-qa.png)

Vị thếHPGQA25cpgiávốn18,5; lãi38,75nghìn,tỷtrọng18,38%; đã xóa lại trênQA.


![09-bao-cao-tin-hieu.png](images/09-bao-cao-tin-hieu.png)

Tín hiệu đã lưu có mã,ngày,quy tắc,nút Mởphântích.


![10-rss-phobert.png](images/10-rss-phobert.png)

KhoRSS sau cập nhật thật có3tin danh mục; chưa phân loại vẫn hiển thị.


![10b-phobert-suy-luan-that.png](images/10b-phobert-suy-luan-that.png)

Nút Phântíchtin trảTíchcực bằngcheckpointthật, không phải đánh giá tập test.


![11-chatbot-goi-y-pvd.png](images/11-chatbot-goi-y-pvd.png)

Gợi ý lấy đúngPVD/bản lịch sử, không mã mặc định.


![12-chatbot-bam-goi-y.png](images/12-chatbot-bam-goi-y.png)

Một câu bấm, có hai ngày/RS1,74điểmphầntrăm/linknguồn.


![13-chatbot-mobile.png](images/13-chatbot-mobile.png)

390×844: đọc được hỏi tiếpVN30 cùng13/11–20/11 và nút gợi ý.


![14-chatbot-bai-bao-goi-y.png](images/14-chatbot-bai-bao-goi-y.png)

Bài đang chọn có gợi ý tóm tắt/hỏi số liệu và nguồn bài gốc.


![15-chatbot-qwen-phan-hoi-dung-luot.png](images/15-chatbot-qwen-phan-hoi-dung-luot.png)

Khôi phục đúng turn Qwen đã trả lời về vốn điều lệ100tỷ; JSON chứng minh đã đổi bài khi đang đợi, ảnh chụp lại sau khi khôi phục hội thoại.


![16-tong-quan-thieu-vn30.png](images/16-tong-quan-thieu-vn30.png)

VN30 thiếu hiện—; VNINDEX vẫn có giá, các khối khác đang tải riêng.


![17-chatbot-ai-tam-dung.png](images/17-chatbot-ai-tam-dung.png)

Ollama dừng thật, trạng thái ghi vẫn tra giá/chỉ số được.


![17b-chatbot-ai-loi-nhung-giu-noi-dung.png](images/17b-chatbot-ai-loi-nhung-giu-noi-dung.png)

Khôi phục turn lỗiAI còn nguyên nội dung và nútThử lại; ảnh chụp sau khi model phục hồi, log ghi lần gọi lúcOllama dừng thật.


![90-loi-nhan-tin-hieu-khong-kich-hoat.png](images/90-loi-nhan-tin-hieu-khong-kich-hoat.png)

CaQAno_trigger bị Reports ghiTheo dõi, lỗiM04 còn mở.


![91-loi-hai-diem-co-ban-pvd.png](images/91-loi-hai-diem-co-ban-pvd.png)

CùngPVD có dảiCơbản51 nhưng nhận xét28/100, lỗiF04 còn mở.
