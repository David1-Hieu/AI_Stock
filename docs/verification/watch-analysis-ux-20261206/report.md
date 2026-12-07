# Theo dõi → Phân tích → quay lại — 06/12/2026

## Kết quả

Đã chỉnh trực tiếp frontend Flask. Giữ nền tối/navy/cyan, route và API hiện có, cách tính, dữ liệu đã lưu, điểm số, PhoBERT và scheduler. Không thêm dependency. Main Flask `http://127.0.0.1:5000`, PID **30152**, shared Python `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, Vnstock6.0.1, chạy qua run.ps1; giữ đang chạy. Trước restart kiểm tra không có analysis job queued/running. Cổng5012 dùng bản sao SQLite riêng và service fixture cho các tình huống chờ/lỗi; dừng sau kiểm chứng.

## Quan sát trước sửa

- Theo dõi có7mã nhưng bảng cao1.161px ởdesktop và1.210px ởmobile do mỗi hàng chứa giờ thử/cập nhật, ngày thêm, thời điểm phân tích và3nút xếp dọc. Giá/tín hiệu khó quét. FRT/MWG/DGW có giá04/12 nhưng tín hiệu20/11 chỉ khác dòng ngày nhỏ, chưa có nhãn cũ.
- Chưa có tìm trong danh sách/sắp xếp và bộ nhớ vị trí để trở lại cùng danh sách. Cơ chế mở job đã lưu/khôi phục tab/jobnền đã có; không viết lại worker.
- Mobile có dải “Đã phân tích gần đây” xuống nhiều hàng, đẩy kết quả xuống sâu. Tab5phiên trải đều chín ô, mốc/nguồn điểm dài và thiếu nhóm quan hệ. Gợi ý chat trước chỉ hiện2câu và có thể đề nghị so chỉ số chỉ vì có start_date, dù thiếu RS.
- Native scrollbar tối đã có từ lượt trước, không còn rãnh trắng trong trạng thái đo. Giữ8px #52677B/hover#71899D và forced-colors. Bảng có overflow-y:auto theo CSScomputed nhưng **không có khoảng cuộn dọc riêng** (scrollHeight=clientHeight); không biến overflow-y:hidden thành cách che dữ liệu.

Hướng Unslop: sản phẩm giúp đọc dữ liệu đầu tư đã lưu; tính cách rõ ràng, có mốc thời gian, dễ so sánh; bối cảnh bảng giá và báo cáo; màu nổi bật dành cho mã đang xem/biến động có nghĩa; chi tiết nhận diện là ngày giá riêng với ngày tín hiệu. Đây là polish theo thương hiệu hiện có, người dùng đã cho phép sửa trực tiếp nên không thêm vòng duyệt hướng thiết kế. Tham khảo Unslop by Damir Sokolovsky, CC BY4.0.

## Thay đổi đã triển khai

**Theo dõi:** đưa mã/giá/biến động/tín hiệu sang các cột đầu; chữ số tabular/căn phải, mã và tín hiệu căn trái. Nhãn “Tín hiệu cũ” chỉ khi phiên tín hiệu nhỏ hơn phiên giá, giữ cả ngày. Không đổi WATCH hoặc ép trạng thái thiếu thành0. Ngày thêm/giờ phân tích/trạng thái cập nhật và nút cập nhật/thêm vị thế/xóa chuyển vào Chi tiết. Tìm/lọc và sắp xếp ở cạnh bảng, xử lý null riêng; giữ query/sort/scrollX/scrollY theo sessionStorage. Cột mã sticky, trang cuộnY, bảng cuộnX, không chặn wheel/touch. Bảng cùng7mã còn545px. Cột cuối vẫn xem/bấm được trên390px.

**Phân tích:** giữ cụm mã/giá/đơn vị/ngày và chênh so đóng cửa phiên trước; nhãn “Xu hướng kỹ thuật: Giảm” vẫn ở tabKỹthuật, không dùng thay biến động phiên. Thêm lối về Theo dõi, cuộn ngang dải mã gần đây để giảm chiều cao mobile. Giữ tab và URLjob/hash, sidebar trở về đúng job đã xem, URL rõ ràng từ liên kết vẫn được ưu tiên. Backend đăng ký cả kỹ thuật/cơ bản và worker tách vòng đời trang được giữ nguyên. Nhóm tab5phiên: giá, so thị trường, điểm/tín hiệu. Hiển thị hai ngày/hai điểm cạnh mức thay đổi, đưa công thức/nguồn tính lại vào details. Không có6giá thực tế thì không tự gắn nhãn đủ6giá. Các trạng thái thiếu đầu kỳ, chưa chạy/no_trigger/lỗi tiếp tục đọc backend qua signalInfo.

**Chat:** tối đa3câu, tên mã rõ. Gợi ý so chỉ số chỉ khi có cửa sổ và RS hợp lệ (0cũng hợp lệ). Chỉ gợi ý RSI thay đổi khi phiên liền trước có RSI đúng spec14/1D; không nhảy qua phiên thiếu RSI để lấy phiên cũ hơn. Thiếu mốc trước thì chỉ hỏi RSI hiện có. Mobile dùng visualViewport, giữ nút gửi/đóng/ô nhập dễ tới, thu gợi ý khiviewportthấp, Tab không thoát dialog mobile và Esc trả focus về nút mở. Màu bubble/navy-teal, chữ nút gửi tối trêncyan. Không đổi pipeline trả lời hay gọi lại phân tích.

## Kiểm chứng

| Nhóm | Kết quả | Loại dữ liệu |
|---|---|---|
| Main5000, desktop1440×900/mobile390×844, tìmPVD → mở → monitor → về | Đạt, giữfilter/sort, không lỗi JS | Endpoint thực, không chặn/phát lại request |
| Đếm job trênmain | **18 → 18**,0POSTanalysis-jobs khi mở lại | SQLite người dùng, chỉ đọc để đối chiếu |
| Ảnh trước/sau6cặp watch/header/monitor | Đạt cả2width, cùng scroll0hoặc360 | HTML/JS main; đóng băng payloadwatchlist thực và jobPVD thực để dữ liệu hoàn toàn đồng nhất |
| Giữfilter/sort/Y desktop | Y1567 →1567, X0 →0 |26hàng QA thêm ởbrowser, không vàoDBngười dùng |
| Giữfilter/sort/Y/X mobile | Y1740 →1740, X350 →350 | Cùng26hàng QA |
| WorkerHPG khi rời trang + clickđúp |1technical/1financial, chungjob; kết thúc khi ởwatchlist |DBQA saoSQLite; realworker/routes, historicalHPGpayload service mô phỏng |
| F5, browserBack, sidebar mở lạiPVD | Đúng IDjob, không tạojobmới |DBQA; savedcontext thật được sao |
| Thiếu đầu kỳ /0,0điểm/no_trigger /lỗi sinh tín hiệu | Đạt, không thay null bằng0 |Monitorpayload mô phỏng có kiểm soát |
| Tài chính lỗi vẫn cógiá/chart | Đạt |Jobpartialpayload mô phỏng |
| Vuốt ngang + wheel ngang /cột mãsticky/cột cuối | Đạt | NativeChromiumemulatedtouch+wheel; actualwatchlistpayload |
| Chat gợi ý RSI,desktop/mobile | Đạt, RSI50,74so53,42giảm2,68; cả3gợiýrõPVD |SavedPVD01/12/2026trongDBQA; trả lời backend thực |
| Usage từng lượtchat | **fhsc_http=0, ollama_generation=0, ollama_http=0** |Không khẳng định đã chạy Qwen thật, đây là local deterministic answer |
| Input/send/close,390×844 và390×400,Tab/Esc | Đạt |Emulation; chưa cóbànphímđiệnthoạithật |
| Fullunittest | **359đạt/104,339s** | Sau sửa backend/prompts; sau polishURL/CSS cuối chạy lại browsermain+extra |

[Main live](api/main-live-final.json), [16ca chính QA](api/acceptance.json), [3ca bổ sung](api/extra-browser.json), [cuộn native](api/native-scroll.json), [trace worker](api/qa-worker-calls.json), [log359test](logs/unittest-final.log), [diff trong phạm vi](scoped-changes.diff), [manifest](manifest.json). Lượt đầu testprompt cũ thiếu metricVN30 nên fail sau khi siết điều kiện; đã bổ sung fixture đủ metric0 và3ca phủ thiếuRSI/spec/benchmark. Lỗi harness Playwright callback/arg và thời điểm khôi phục scroll đã sửa và chạy lại, không đếm là lỗi ứng dụng.

## Ảnh đối chiếu

Mọi cặp bên dưới có cùng viewport và mã/dữ liệu; ảnhwatchlistmain dùng cùng7mãgiá04/12/2026, trong đóFRT/MWG/DGWtínhiệu20/11. ẢnhanalysisPVDjob6102659202a041488b018a4a984c1783 giá01/12/2026,16,95nghìnđồng/cp. T0=01/12,T−5=23/11, kỹthuật24→50,+26điểm,tổng63,4. Ảnhchatghi rõQA: cùngbảnsaoDB,cùnghộithoạiPVDvàcùngcâutrảlời,khôngphảigiá/dựđoángiả.

| Màn hình | Trước | Sau | Điều kiện |
|---|---|---|---|
| Theo dõi desktop | [Ảnh](images/before-watch-1440.png) | [Ảnh](images/after-watch-1440.png) |1440×900,scroll0,payload thật đóng băng |
| Theo dõi mobile | [Ảnh](images/before-watch-390.png) | [Ảnh](images/after-watch-390.png) |390×844,scroll0,cùng payload |
| Đầu trangPVD desktop | [Ảnh](images/before-analysis-1440.png) | [Ảnh](images/after-analysis-1440.png) |1440×900,scroll0,cùngjob |
| Đầu trangPVD mobile | [Ảnh](images/before-analysis-390.png) | [Ảnh](images/after-analysis-390.png) |390×844,scroll0,cùngjob |
| Theo dõi5phiên desktop | [Ảnh](images/before-monitor-1440.png) | [Ảnh](images/after-monitor-1440.png) |1440×900,scroll360,cùngjob |
| Theo dõi5phiên mobile | [Ảnh](images/before-monitor-390.png) | [Ảnh](images/after-monitor-390.png) |390×844,scroll360,cùngjob |
| Chatmobile **DBQA** | [Ảnh](images/before-chat-390.png) | [Ảnh](images/after-chat-390.png) |390×844,scroll0,cùngPVD/cùnghộithoại; trước nạpCSS/JS cũ đểđối chiếu |

## File và giới hạn

File sửa: `templates/watchlist.html`, `templates/stock_analysis.html`, `static/js/watchlist_page.js`, `static/js/exchange_eod_status.js`, `static/js/analysis_page.js`, `static/js/chatbot.js`, `static/css/usability.css`, `services/chat_prompts.py`, `tests/test_chat_prompts.py`. Đọc/truyvết/copySQLiteQAkhôngxóalịchsử. Giữ9/9hashpredictor/preprocessor/metadata/tokenizerPhoBERTđãkhóa. Khôngsửafundamental/analysis_service/scoring_engine/worker/scheduler/côngthứctàichính. SharedEODscriptchỉđổiđíchhiểnthịstatusvàđọc mã từlinkcóquery, khôngđổigiờ/chukỳ/cậpnhật.

HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, workingtreecónhiềusửachưacommitđượcgiữ. CUA và node helper lỗi đường dẫn workspace cũ; đã đọc ComputerUseguidance rồi dùngEdgePlaywrightfallback. Chưa kiểm thiết bị điện thoại/bàn phímảo thật; không chạy lại luồng tảiBCTCFHSCmới vì chỉ sửaUI, dùngkếtquảthậtđãlưu vàserviceQA cho trạng tháichờ/lỗi. Khôngrerun39caseaudit toànsite, chỉ luồng phạm vi trên. Main giữ chạy, QA dừng.
