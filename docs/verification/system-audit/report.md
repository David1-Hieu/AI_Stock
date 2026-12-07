# AI Stock — xử lý hai lỗi điểm/tín hiệu và kiểm thử lại

Lượt tiếp nối ngày03–04/12/2026, HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772` cùng chỉnh sửa local. Bản sửa có dấu vân tay `babb8e6ae47682a1`; [manifest](fixes-20261203/manifest.json) ghi SHA-256 của 5 file liên quan và runtime thực tế.

**Kết quả mới: 38/39 ca người dùng đạt, 0 lỗi, 1 chưa kiểm được.** Đã thao tác lại 39 ca; ca N05 đã rà lại bằng chứng nhưng chưa đủ điều kiện đánh giá model, không được tính đạt. Không kế thừa ca đạt cũ: cột “Chạy lại” và tệp mới ở bảng dưới chứng minh từng ca. **344/344 unittest đạt trong 87,056 giây**, gồm 11 ca hồi quy mới, tách khỏi 39 ca người dùng. [Log](fixes-20261203/logs/unittest-full.log), [11ca mục tiêu](fixes-20261203/logs/display-regression.log), [ledger](fixes-20261203/api/case-ledger.json).

[Báo cáo trước36/39](report-before-20261203.md) và API/ảnh trước vẫn được giữ riêng; không lấy số cũ để báo đạt trên bản mới. SQLiteQA được backup từDBQA của lượt trước, tách khỏi`data/stock_analyze.db`; các trường hợp lỗi/scheduler/CRUD dùngDBQA riêng. 7 mã theo dõi và 1 vị thế trongDBchính trước-sau giống nguyên các hàng.

## Hai ca lỗi đã xác định và tái hiện

| ID | Màn hình/mã/phiên | Mong đợi | Trước sửa | Sau sửa |
|---|---|---|---|---|
| M04 | Báo cáo & tín hiệu,PVD,01/12/2026 | Đã chạy và không kích hoạt phải nói rõ, không là hành độngWATCH | “Theo dõi” | “Không có tín hiệu kích hoạt” |
| F04 | Phân tíchPVD/tabTổng quan,giá20/11/2026,BCTCQ3/2026,job`audit-pvd-20261120` | Nhận xét và dải điểm cùng loại điểm, cùng bản phân tích | DảiCơ bản51,0; nhận xét28/100 | DảiCơ bản51,0; nhận xét“Điểm cơ bản51/100” |

**M04:** Người dùng từng thấy “Theo dõi” vì Reports lấy `x.action=WATCH` mặc định trong kho thay cho trạng thái thật của payload; [ảnh sau](fixes-20261203/images/M04-after.png) và [JSON/SQL không đổi](fixes-20261203/api/two-defects-after.json) xác nhận nhãn đã được sửa bằng đúng payload.

**F04:** Người dùng từng thấy 51 và 28 trong cùng màn hình vì nhận xét đọc bộ điểm legacy còn dải điểm đọc Scoring Engine v2; [ảnh sau](fixes-20261203/images/F04-after.png) cùng [JSON](fixes-20261203/api/two-defects-after.json) xác nhận hai nơi hiện 51 mà không sửa điểm hoặc lịch sử đã lưu.

### M04: truy từ nguồn đến UI

| Chặng | Field/giá trị thực tế | Kết luận |
|---|---|---|
| Kết quả quy tắc được ghi trênQA | `payload.success=true`, `payload.signals=[]`, không`system_action` | Không có hành động nào trong payload |
| SQLite | PVD,`analysis_date=2026-12-01`,`created_at=2026-12-03T21:25:46+07:00`,`window_sessions=5`; cột`action=WATCH` | `database.save_recommendation`mặc địnhWATCH khi không có hành động; không đủ chứng cứ rằng quy tắc trảWATCH |
| Flask | `GET /api/recommendations/latest`giữ`x.action=WATCH`vàpayloadrỗngtínhiệu | APIkhông đổi nghĩa/không mất payload |
| UItrước | `static/js/reports_page.js`đọc`p.system_action||x.action` | **Điểm lệch đầu tiên khi diễn giải:** fallback cột mặc định thành tín hiệu |
| UIsau | `StockApp.signalInfo(x)`đọc trạng thái hoàn tất/hành độngtườngminh/`signals=[]` | `no_trigger`,hiện“Không có tín hiệu kích hoạt” |

Đối chứng cùng bảng: PVDphiên30/11có`payload.system_action=WATCH`,tạo01/12lúc03:01, vẫn hiện“Theo dõi” đúng. Ngày nguồn dùng`analysis_date`, không dùng ngày tạo sau nửa đêm. Bảngrecommendations là bản hiện hành theo khóa(mã,ngày,window); các lầnghiđè đượcarchive`analysis_revisions`ởluồngsẵn có. Bản sửa không đổi truy vấn chọn bản ghi, khôngxóa/ghi lại lịch sử; hàm trình bày chỉ dùng payload của chính dòng được chọn.

`signalInfo`phân biệt:complete+cóhànhđộng→hànhđộng;success+khônghànhđộng+signalsrỗng→no_trigger;not_run/analysis_required→chưa chạy;incomplete→chưa đủ;error/failed→gặp lỗi. Dữ liệu legacy thiếu trạng thái hoàn tất hiện“Chưa xác minh trạng thái tín hiệu”, không khẳng địnhđãchạy hoặc khôngkíchhoạt. Hàm được dùng chung ở Báo cáo, Tổng quan thị trường và vùng tín hiệu trong Phân tích cổ phiếu.

### F04: truy từ nguồn đến UI

| Chặng | Field/giá trị | Kết luận |
|---|---|---|
| Bộ tính cũ | `fundamental.score.score=28`, `summary_vi`ghi28/100 | Là điểm cơ bản legacy, không phải tổngđiểm54,94 hoặc kỹ thuật24 |
| Bộ tính hiện hành | `scoring.version=2.0`,profile`generic-v2`, `components.fundamental.score=51` | Là nguồn đang dùng cho dảiCơbản và tabCơbản |
| SQLitejob | `id=audit-pvd-20261120`,revision1,complete,price_date20/11,BCTCQ3/2026 | Jobhiện tại trongQA làpayload phátlại, được ghi23:50:44 ngày03/12; ngày phân tích khác ngàygiá |
| Flask | `GET /api/analysis-jobs/audit-pvd-20261120`giữ cả2nhánh | JSONkhông tự chọn nhầm điểm |
| UItrước | Dảiđiểm đọc`scoring.components`;`renderOverview`đọc`f.score.summary_vi` | **Điểm lệch đầu tiên:** chọn hai phiên bản điểm cho cùng nhận xét |
| UIsau | `fundamentalAssessment(f,scoring)`chọn component nếu có; dùng cùng nguồn cho dảiđiểm/nhậnxét | 51/100, không đưa tổngđiểm hoặc giá vào phép thay thế |

Giữ score0hợp lệ, componentthiếu/null không rơi vềlegacy28; bundlecũ hoàn toànkhôngcócomponent vẫn có thể đọclegacy nhưng được ghi rõ“bộ điểm cũ”. Ngân hàng giữ nhãnđánhgiámộtphần. Không dùnggrade tổngđể suygrade cơbản. `fundamental.score`cũ vẫn nguyêntrongJSON/SQLite; chỉ phầnhiểnthịđãđượcchọnđúngnguồn.

Đã thử thêm ba jobQAcùngmã/cùngphiên với điểm88,0,null và mởđíchdanhjobgốc51; F5vẫn đúngID/điểm, không lấylượt mới hơn theo cùng ngày đểghiđè bảnđangxem. [Bằng chứng](fixes-20261203/api/zero-missing-job-selection.json). Bản gốc `result_json` không đổi; các bản thử được xóa khỏiQA sau phép thử.

### File sửa và kiểm thử hồi quy

- `static/js/common.js`:haihàm trình bày thuần`signalInfo`(dòng28),`fundamentalAssessment`(dòng41).
- `static/js/reports_page.js` và `static/js/dashboard_page.js`: dùng cùng trạng thái từ payload, không fallback WATCH từ cột mặc định. Dashboard cũng đã được kiểm tra bằng JSON thật của QA.
- `static/js/analysis_page.js`:dòng437/450chọnnhậnxétcùngcomponent;dòng495giữ0/null;vùngtínhiệudùnghàmchung.
- `tests/test_display_result_consistency.py`:11testmục tiêu cho hai lỗi,0/null,bộđiểmcũ,bankpartial,vàcáctrạngtháiquytắc.

Ảnh chụp thật khi chưa sửa được giữ trong `before/original-*.png` và `before/original-two-defects-before.json`. Cặp so sánh cuối phát lại asset JS đã lưu trước sửa trên **cùng SQLite/payload**, sau đó chụp bản sau; không chỉnh pixel. Cùng Microsoft Edge, zoom 100%, 1440 × 900: M04 cuộn 0 và F04 cuộn 381 ở cả hai tấm. Ô PhoBERT được mở ở cả hai bản để chiều cao nội dung không kẹp vị trí cuộn. [Manifest](fixes-20261203/manifest.json) kiểm tra viewport, scroll và dữ liệu nguồn giống nhau.

## Kết quả chạy lại39ca người dùng

Mỗi hàng là ca cũ đã được chạy lại trên nguồn mới; cảnh lỗi/nguồn được mô phỏng vẫn ghi rõ, không được gọi là kiểm chứnglive. Không có ca nào chỉ kế thừa kết quả cũ.

| ID | Thao tác/kỳ vọng | Kết quả quan sát mới | Trạng thái | Chạy lại / nguồn / tệp |
|---|---|---|---|---|
| P01 | Thêm vị thế rồi sửa số lượng/giá vốn; tạo app mới đọc lại → Giữ đúng dữ liệu qua vòng đời ứng dụng | Thêm/sửa 25 cp, giá vốn19, đọc lại bằng Flask app mới còn nguyên | Đạt | Đã chạy lại trên bản sau sửa · API thật, DB QA · [Tệp](fixes-20261203/api/P01.json) |
| P02 | Nhập số lượng sai; xóa vị thế → 400 và danh mục trống hợp lệ | Số lượng sai bị400, xóa vị thế về danh mục trống | Đạt | Đã chạy lại trên bản sau sửa · API thật, DB QA · [Tệp](fixes-20261203/api/P02.json) |
| W01 | Thêm SHS; đọc lại; xóa → Mã đúng, tác vụ cập nhật đăng ký ở backend | Thêm/đọc lại/xóa SHS; bootstrap queued, không lấy giá trong request | Đạt | Đã chạy lại trên bản sau sửa · API thật, DB QA · [Tệp](fixes-20261203/api/W01.json) |
| S01 | Chạy HPG/PVD/ZZZ qua route thật → Bảng từng phần; không đổi điểm giữa bộ lọc/phân tích | 2 mã hợp lệ giữ kết quả, ZZZ thiếu; điểm HPG bằng endpoint cùng kỳ | Đạt | Đã chạy lại trên bản sau sửa · Payload nguồn phát lại, route/scorer thật · [Tệp](fixes-20261203/api/S01.json) |
| S02 | Tất cả nguồn lỗi; nhập mã sai → Giữ kết quả cũ; không giả bảng rỗng thành thành công | Nguồn lỗi toàn bộ giữ file kết quả tốt, mã sai trả400 | Đạt | Đã chạy lại trên bản sau sửa · Lỗi nguồn mô phỏng · [Tệp](fixes-20261203/api/S02.json) |
| A02 | Nguồn lỗi xác thực lần đầu; Thử lại; hai lần bấm nhanh → Lượt mới vượt xác thực, job đang chạy được dùng chung | Retry có ID mới, bấm trùng cùng ID; hồ sơ gọi2 lần, kỹ thuật/cơ bản1 lần | Đạt | Đã chạy lại trên bản sau sửa · Nguồn mô phỏng, worker/API thật · [Tệp](fixes-20261203/api/A02.json) |
| M01 | Đọc 6 giá chốt với chỉ số cùng hai ngày → TB5, biến động6 giá, RS đúng; thiếu VN30 không mất VNINDEX | TB103; lợi suất5%; RS VNINDEX2 điểm%; VN30 thiếu giữ null | Đạt | Đã chạy lại trên bản sau sửa · OHLCV mô phỏng · [Tệp](fixes-20261203/api/M01.json) |
| M02 | Hai điểm bằng0 rồi bỏ mốc đầu → 0 là dữ liệu hợp lệ; thiếu lịch sử là null | Thay đổi0 điểm hợp lệ; thiếu mốc đầu trảnull kèm ngày thiếu | Đạt | Đã chạy lại trên bản sau sửa · Điểm/OHLCV mô phỏng · [Tệp](fixes-20261203/api/M02.json) |
| M03 | Bản ghi sau nửa đêm; không kích hoạt; lỗi bộ quy tắc → Tra theo ngày dữ liệu và phân biệt ba trạng thái | Ngày dữ liệu30/11 khớp bản tạo01/12; không kích hoạt và lỗi là hai trạng thái | Đạt | Đã chạy lại trên bản sau sửa · Bản ghi QA mô phỏng · [Tệp](fixes-20261203/api/M03.json) |
| E01 | Chạy 14:44/14:45/14:59/15:00; restart và ngày nghỉ → Đúng sàn, một mã nhiều danh sách không tải trùng | 14:45 HOSE;15:00 HNX/UPCOM và đối soát HOSE; union chống trùng; restart/nghỉ không gọi thêm | Đạt | Đã chạy lại trên bản sau sửa · Đồng hồ/lịch/nguồn mô phỏng · [Tệp](fixes-20261203/api/E01.json) |
| E02 | Khởi động sau giờ; nguồn trả phiên cũ rồi trả phiên mới → Không gắn ngày mới cho giá cũ; thử lại có trạng thái | Khởi động14:50 xử lý bùHOSE; nguồn phiên cũ chờ, phiên mới hoàn tất | Đạt | Đã chạy lại trên bản sau sửa · Đồng hồ/nguồn mô phỏng · [Tệp](fixes-20261203/api/E02.json) |
| N02 | Một bài gắn HPG/PVD; URL tracking trùng; suy luận lỗi → Chống trùng URL, nhiều mã, tin vẫn hiển thị | Một URL chuẩn gắn2mã; cập nhật lại không sinh trùng; model lỗi vẫn hiện tin | Đạt | Đã chạy lại trên bản sau sửa · RSS/model mô phỏng · [Tệp](fixes-20261203/api/N02.json) |
| N03 | Nguồn RSS timeout sau khi đã có tin → Giữ tin và phân biệt lỗi nguồn | RSS timeout giữ một bài gắn hai mã đã lưu | Đạt | Đã chạy lại trên bản sau sửa · Nguồn mô phỏng · [Tệp](fixes-20261203/api/N03.json) |
| C03 | Hỏi kỳ số liệu khi chỉ có mô tả RSS → Giữ đúng mức đọc và nguồn của bài | Câu trả lời ghi rõ chỉ dựa mô tả RSS, không giả đã đọc thân bài | Đạt | Đã chạy lại trên bản sau sửa · RSS/model mô phỏng · [Tệp](fixes-20261203/api/C03.json) |
| S03 | Nhập3mã, bấm chạy, lọc đạt điều kiện, sắp xếp/đặt lại → Giữ mã hợp lệ, hiển thị lỗi từng mã, bộ lọc làm việc trên kết quả | 3 dòng, ZZZ bị loại khi bật lọc, nút chạy thoát trạng thái bận | Đạt | Đã chạy lại trên bản sau sửa · UI Flask, response từ route/scorer phát lại · [Tệp](fixes-20261203/images/02b-bo-loc-tung-phan-qa.png) |
| S04 | Thêm HPG từ dòng kết quả vào Theo dõi → POST thành công và mã xuất hiện đúng1lần | Mã xuất hiện ở GETwatchlist trên DB QA | Đạt | Đã chạy lại trên bản sau sửa · UI thật / QA DB · [Tệp](fixes-20261203/api/ui-mutations.json) |
| W02 | Thêm SHS, F5, xóa qua nút trên dòng → Giữ mã sau F5; xóa đúng mã | Thêm/đọc lại/xóa đạt; mã thiếu giá hiển thị chưa có | Đạt | Đã chạy lại trên bản sau sửa · UI thật / QA DB · [Tệp](fixes-20261203/api/ui-mutations.json) |
| P03 | Thêm/sửa HPG qua form, F5, kiểm tra lãi lỗ, xóa → Số lượng/giá vốn/P&L khớp phép tính; không nhầm vị thế | 25cp ×(giá−18,5), đọc lại đúng rồi xóa | Đạt | Đã chạy lại trên bản sau sửa · UI thật / QA DB · [Tệp](fixes-20261203/images/08b-danh-muc-sua-vi-the-qa.png) |
| W03 | Nguồn/API503 lúc mở trang rồi bấm Thử lại → Thông báo lỗi rõ, thử lại phục hồi bảng | Có lỗi tải rồi phục hồi7mã, không giả giá0 | Đạt | Đã chạy lại trên bản sau sửa · HTTP mô phỏng trên UI Flask · [Tệp](fixes-20261203/api/ui-mutations.json) |
| M04 | Hiển thị bản ghi success=true, signals=[], không có system_action → Không có tín hiệu kích hoạt, khớp monitor.signal_status=no_trigger | PVD01/12: Không có tín hiệu kích hoạt ở Báo cáo và Tổng quan; WATCH tường minh30/11 vẫn Theo dõi; payload/SQL đối chứng không đổi | Đạt | Đã chạy lại trên bản sau sửa · Bản ghi tạo bởi helper SQLite thật trên DB QA, phát lại JSON lên UI · [Tệp](fixes-20261203/api/two-defects-after.json) |
| D01 | Mở dashboard đã lưu → Ngày, đơn vị, chỉ số và danh mục đúng | VNINDEX 1.669,74; VN30 1.772,48 ngày 02/12, cùng vùng nhìn với lãi/lỗ | Đạt | Đã chạy lại trên bản sau sửa · Thật đã lưu · [Tệp](fixes-20261203/api/ui-screens-chat.json) |
| D02 | Phát lại dashboard thiếu VN30 → Giữ null; chỉ số khác vẫn hiện | VN30 —; VNINDEX vẫn 1.669,74; không NaN | Đạt | Đã chạy lại trên bản sau sửa · Mô phỏng thiếu trường trên UI · [Tệp](fixes-20261203/api/final-ui-checks.json) |
| A01 | Bấm HPG; rời trang khi BCTC đang chạy; quay lại/F5/hai tab → Giá trước; worker tiếp tục; cùng job | Job 69f8e10aaec145a3a76ba1bf16d297c3: ACK202 0.41s; giá 9.381s; hoàn tất 94.848s; 53 HTTP FHSC. Rời trang/F5/hai tab cùngID. | Đạt | Đã chạy lại trên bản sau sửa · FHSC thật / Flask QA qua run.ps1 · [Tệp](fixes-20261203/api/hpg-live.json) |
| F01 | Phát lại PVD lịch sử, chuyển Quý/Năm → Đúng mốc và YoY, không đổi số năm | EPS 975,424…; PE 16,608…; PB 0,87444…; YoY 25,01/-70,5; năm giữ 15,17/0,94/1.868 | Đạt | Đã chạy lại trên bản sau sửa · Frame FHSC phát lại + BCTC đã đối chiếu · [Tệp](fixes-20261203/api/pvd-replay-trace.json) |
| F02 | Đọc JSON và UI HPG vừa hoàn tất → Kỳ/nguồn/ước tính khớp | HPG gọi thật mới: giá20.100đ03/12, EPSước tính3250,80668, PE6,18/PB1,14; điểm cơ bản77; đầu vào cổ phiếu bổ sung đã đối chiếu | Đạt | Đã chạy lại trên bản sau sửa · Giá/BCTC FHSC thật + bản ghi định giá đã đối chiếu · [Tệp](fixes-20261203/api/hpg-live-job.json) |
| F03 | Mở ACB đã lưu, kiểm tra đầu vào thiếu → Không điền số năm vào ô quý; null có lý do | Đọc lại stateACB trênFlask: ROE17,5577%năm2025, điểm65; các chỉ tiêu chưa đủ đầu vào vẫnnull và cólýdo; UIđã mở lại | Đạt | Đã chạy lại trên bản sau sửa · Thật đã lưu, không gọi mới · [Tệp](fixes-20261203/api/acb-saved.json) |
| F04 | Mở Tổng quan PVD cùng job → Nhận xét khớp bộ điểm đang dùng | Dải điểm và nhận xét cùng51/100 từscoring.components.fundamental; nguồnlegacy28 vẫn được giữ nguyên, F5/jobcùngphiên/0/null đã thử riêng | Đạt | Đã chạy lại trên bản sau sửa · Cùng JSON phát lại / UI thật · [Tệp](fixes-20261203/api/two-defects-after.json) |
| N01 | Cập nhật feed thật hai lần → Một lần/feed/lượt; chống trùng | Hai lượt thật 5.972s/5.72s; 7feed/7HTTP; mỗi lượt300bài; mới1rồi0; matched3/analyzed0. | Đạt | Đã chạy lại trên bản sau sửa · RSS HTTP thật, kho QA · [Tệp](fixes-20261203/api/rss-live-2.json) |
| N04 | Ba tiêu đề và đầu vào rỗng → Checkpoint thật; nhãn và lỗi rỗng đúng | Tích cực/Trung tính/Tiêu cực; rỗng400; UI có kết quả | Đạt | Đã chạy lại trên bản sau sửa · Checkpoint thật, mẫu minh họa · [Tệp](fixes-20261203/api/phobert-real.json) |
| N05 | Tìm test độc lập gắn checkpoint → Có n/macro-F1 khi đủ căn cứ | Repo không cótest độc lập; ngoài repo cóCSV9903mẫu(0:2022/1:4397/2:3484), nhưng không cómanifest split/hash nối checkpoint; reportcũ2008mẫu không đủ xác minh; không báoF1hiện tại | Chưa kiểm được | Đã rà lại, chưa đủ điều kiện đánh giá · Kiểm tra file · [Tệp](fixes-20261203/api/phobert-evaluation-audit.json) |
| C01 | Mở/bấm gợi ý PVD; Enter VN30; xem mobile → Đúng1turn, giữ mã/kỳ, không gọi nguồn/model | Bấm1turn; Enter giữ13/11–20/11; 0FHSC/0Ollama; mobile có câu hỏi/nút | Đạt | Đã chạy lại trên bản sau sửa · PVD phát lại đã lưu / browser thật · [Tệp](fixes-20261203/api/ui-screens-chat.json) |
| C02 | Tắt Ollama; hỏi giá/RSI, hỏi tiếp VN30/HPG; xem bản cũ/mới → Tra cứu vẫn chạy, tách ngày | RSI20/11=37,50; mới nhất02/12=50,20; HPG đúng mã; các lượt0FHSC/0Ollama | Đạt | Đã chạy lại trên bản sau sửa · Giá thật đã lưu; dừng Ollama thật · [Tệp](fixes-20261203/api/offline-chat.json) |
| C04 | Hỏi bài100tỷ rồi đổi bài khi chờ → Phản hồi giữ đúng lượt/bài | Qwen thật 17.89s, 0FHSC/1OllamaHTTP/1generation; đổi bài không gán nhầm câu trả lời. | Đạt | Đã chạy lại trên bản sau sửa · Bài thật đã lưu; Qwen thật, cache tách riêng · [Tệp](fixes-20261203/api/chat-article-real.json) |
| C05 | Hỏi tự do khi Ollama đã dừng → Lỗi dễ hiểu, thử lại được, giữ tin | Ollama dừng thật: tự do báo retryable;0FHSC/1HTTPmôhình lỗi; counter ghi1lượt thử generation, không phải suy luận hoàn tất; nội dung vẫn còn | Đạt | Đã chạy lại trên bản sau sửa · Ollama tắt thật · [Tệp](fixes-20261203/api/offline-chat.json) |
| C06 | Giữ GETjob lịch sử, hỏi RSI phiên này → Không rơi sang dữ liệu latest khác ngày | data_pending=true; báo đợi bản PVD;0FHSC/0Ollama; sau đó tải cùng job | Đạt | Đã chạy lại trên bản sau sửa · Độ trễ mạng mô phỏng / backend thật · [Tệp](fixes-20261203/api/final-ui-checks.json) |
| C07 | Hỏi PE/PB/EPS rồi chuyển Năm hỏi lại → Khớp UI, kỳ, phương pháp | Quý16,61/0,87/975 ước tính; Năm15,17/0,94/1.868;0FHSC/0Ollama | Đạt | Đã chạy lại trên bản sau sửa · Job lịch sử phát lại đã lưu · [Tệp](fixes-20261203/api/final-ui-checks.json) |
| C08 | Bấm gợi ý hai lần cùng event loop → Một POST/một lượt | Đúng1POST và1turn mới | Đạt | Đã chạy lại trên bản sau sửa · Browser thật / DB QA · [Tệp](fixes-20261203/api/final-ui-checks.json) |
| U01 | 1440/1024/390/desktop thấp;1/40dòng; phím/kéo/vuốt/forced-colors → Không tràn trang/mất cột; cuộn đúng vùng | 35 kiểm tra đạt; drag296px/touch185px; JSerrors=[]; forced-colors auto | Đạt | Đã chạy lại trên bản sau sửa · UI thật, dòng nhân bản chỉ cho layout · [Tệp](fixes-20261203/api/scrollbars-final.json) |
| U02 | Mở các màn hình, chụp cùng Edge/zoom → Không lỗiJS/tràn ngang ở bộ màn hình chụp | 14ảnh lượt chính, thêm ảnh focus;1440×900/390×844,zoom1; pageerrors=[] | Đạt | Đã chạy lại trên bản sau sửa · UI Flask, nguồn theo từng ảnh · [Tệp](fixes-20261203/api/ui-screens-chat.json) |

## Số đo trên bản cuối

| Luồng | Số đo mới | Điều kiện |
|---|---|---|
| HPG/FHSC thật | Giá 9,381 giây; hoàn tất 94,848 giây; 53 HTTP; ACK202 sau 0,41 giây | Job `69f8e10aaec145a3a76ba1bf16d297c3`; rời trang, F5 và hai tab dùng chung job |
| PVD lịch sử phát lại | EPS975,4242317 đồng/cp; P/E16,608158; P/B0,874445 | UI975/16,61/0,87; BCTCQ3/2026, giá16.200đ ngày20/11; YoY25,01%/-70,5%; Năm15,17/0,94/1.868 |
| RSS thật, hai lượt | 5,972/5,72 giây; 7HTTP/7feed mỗi lượt; 300bài | Nhập mới 1 rồi 0; matched3, analyzed0; không có tiêu đề phù hợp mới cần phân loại |
| PhoBERT thật | 0,432/0,058/0,052 giây; đầu vào rỗng trả400 | Model/tokenizer tái sử dụng trong tiến trình; ba mẫu minh họa không phải đoF1 |
| Qwen bài báo thật | 17,89 giây; 0FHSC/1OllamaHTTP/1generation | Câu hỏi mới tránh cache; tóm tắt đọc cache được ghi riêng |
| Ollama tắt thật | Tám lượt local/cache không gọiFHSC/Ollama; tự do báo retryable | Lượt tự do ghi1HTTP lỗi và1attempt generation, không có suy luận hoàn tất |
| Thanh cuộn |35thao tác con đạt |1440/1024/390px, desktop thấp, phím/kéo/vuốt/forced-colors; gom vàoU01 |
| Unittest |344/344 đạt trong87,056 giây |Bản cuối có cả sửa nhãn ởDashboard, không dùng số333 của lượt trước |

Không đổi rate limit0,6request/giây, phân trang hoặc cache. Điều kiện cache hồ sơ và ngày xác nhận nến khác mốc trước nên không dùng chênh lệch request để kết luận tối ưu hiệu suất. QA5012 chạy qua `run.ps1`, RSS scheduler tắt và controller giữ leader lockEOD để không lẫn lượt nền vào phép đo. Ca lịch sàn/ngày nghỉ/bù/nguồn trễ dùng đồng hồ giả lập và SQLite riêng.

## PhoBERT: đánh giá độc lập còn thiếu bằng chứng gì?

Checkpoint đang dùng là `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`, SHA-256 `1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`. Metadata/config xác nhận 0 = negative, 1 = neutral, 2 = positive; max_length = 256, clean_text_v1, word_segmentation = false. Giữ nguyên pipeline này. [Bằng chứng chi tiết](fixes-20261203/api/phobert-evaluation-audit.json).

| Bằng chứng tìm được | Kết quả đối chiếu | Có dùng để báo đánh giá checkpoint hiện tại không? |
|---|---|---|
| Dataset/test trong repo | Không có CSV hoặc bản test độc lập có nhãn | Chưa đủ |
| `D:/Sentiment VietNam/final_dataset.csv` | Có 9.903 mẫu, cột text/label; nhãn 0: 2.022, nhãn 1: 4.397, nhãn 2: 3.484. SHA-256: `24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf` | Đây là toàn bộ dataset, không phải số mẫu test độc lập |
| Notebook ngoài repo | Chia stratified với test_size=0,2, random_state=42; CSV hiện tại sẽ tạo 1.981 mẫu test. Các ô đánh giá không có output đã lưu | Chưa có manifest/hash của split nối với lần train checkpoint; không khẳng định mẫu chưa từng dùng train/tuning |
| Notebook cũ trong repo | Báo cáo test đã lưu có 2.008 mẫu; tên lớp in positive/neutral/negative với support 408/896/704, macro-F1 đã làm tròn 0,97 | Không có SHA checkpoint/dataset. Thứ tự tên positive/negative in ngược mapping đã xác nhận. Không coi là kết quả model đang dùng |
| Checkpoint ngoài repo | `D:/Sentiment VietNam/phobert_finetuned.pth` có SHA `2d6a8fa589d4f44d982a622a297a88ae19b0def286433d1f2440962ff01e9bd3`, khác model triển khai; `D:/phobert_finetuned.pth` mới khớp SHA model hiện tại | Không thay model hoặc ghép báo cáo của model khác |

**N05 vẫn chưa kiểm được.** Cần tập held-out có nhãn thật hoặc manifest xác nhận ID/hash split, phiên bản CSV và tiền xử lý, gắn với checkpoint hiện tại; đồng thời xác nhận tập này không dùng train/tuning. Vì vậy `n_test_verified`, `macro_f1` và `confusion_matrix` vẫn null. Không lấy dự đoán PhoBERT làm đáp án và không suy ma trận nhầm lẫn từ các chỉ số đã làm tròn.

## Bằng chứng và lệnh chạy

```powershell
cd 'D:\Graduate project\Graduate project'
.
un.ps1
& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest discover -s tests -q
& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest tests.test_display_result_consistency -v
```

Cácscriptthựctếở[scripts](fixes-20261203/scripts);Playwrightcủaphiênnàyqua`PYTHONPATH=C:/Users/ASUS-PRO/AppData/Local/Temp/ai-stock-browser-qa`.Scriptmutation/lịchchỉdùngQA,khôngchạyvàoDBcánhân. Lỗiharnessbanđầu(assertđườngdẫnnesting/routecallback)đãđượcsửavàchạylại;khôngđượcđếmthànhlỗisảnphẩm. Gitdiffđượcđốichiếuvớibảnchụptrướclượt,khôngresetthayđổicủangườidùng.

## Hai cặp ảnh trước/sau

### M04 — PVD01/12/2026

![M04 trước](fixes-20261203/images/M04-before.png)

Trước: dòng PVD ngày 01/12 hiện “Theo dõi” dù payload không có hành động và signals rỗng.

![M04 sau](fixes-20261203/images/M04-after.png)

Sau: cùng dòng/cùng JSON hiện “Không có tín hiệu kích hoạt”; PVD ngày 30/11 có WATCH tường minh vẫn hiện “Theo dõi”.

### F04 — PVD20/11/2026,BCTCQ3/2026

![F04 trước](fixes-20261203/images/F04-before.png)

Trước: dải Cơ bản 51 nhưng nhận xét 28/100, do đọc hai bộ điểm.

![F04 sau](fixes-20261203/images/F04-after.png)

Sau: nhận xét và dải điểm cùng 51; giữ giá, ngày, BCTC và tổng điểm. Hai ảnh có cùng scroll 381 và viewport 1440 × 900.


Đối chiếu bổ sung: [nhãn Dashboard, khôi phục nút thử lại chat và tám trang trên cổng5000](fixes-20261203/api/final-smoke.json). Các trường hợp mô phỏng giữ loại bằng chứng riêng trong ledger; không có ca kế thừa kết quả cũ.


## Chốt phiên bản và kiểm tra PhoBERT — 06/12/2026

Giữ kết quả đã kiểm chứng 38/39 ca người dùng, 0 lỗi, 1 chưa kiểm chứng và 344 unittest; lượt chốt không chạy lại toàn bộ test. Commit và thay đổi chưa commit, hash bốn ảnh M04/F04, truy vết checkpoint/tokenizer trong Flask thật, bằng chứng đánh giá cũ và danh sách file còn thiếu ở [báo cáo chốt](sealed-20261206/report.md) và [manifest](sealed-20261206/version-seal.json). Ca N05 vẫn chưa kiểm chứng; không lấy kết quả notebook cũ làm chất lượng checkpoint hiện tại.

Unittest chạy lại khi chốt ngày06/12: **344/344 đạt trong105,162giây** ([log mới](sealed-20261206/logs/unittest-current.log)). `requirements.txt` có khác biệt so với manifest cũ, đã lưu riêng; không khẳng định đã chạy lại39ca người dùng trên cấu hình mới. Bốn ảnhM04/F04 và mã sửa của chúng giữ nguyên hash.


## Kiểm tra tái lập và môi trường sạch — 06/12/2026

[Báo cáo mới](repro-20261206/report.md): chưa xác minh preprocessing lúc train; manual/RSS khớp token nội dung3/3, khác padding ở1mẫu. Cài sạch nguyên bản thất bại vì thiếu kho Vnstock; đã bổ sung extra-index chính thức, cài lại vàpipcheckđạt. Flaskvenvmới chạy22testmục tiêuđạt vàgọiBộlọc/PhântíchHPGquaFHSCthật thànhcông. Khôngcoiđâylàchạylạitoànbộ39ca/344test. GiữhashM04/F04; filecacheBộlọcgầnnhấtđượccậpnhậtkhichạythử,đượcghirõtrongbáocáo.


## Notebook train bổ sung — 06/12/2026

[Truy vết mới EDA → train → Flask](provided-train-20261206/report.md): notebook `D:/2_0_model_prototyping_ipynb (1).ipynb` có gọi Underthesea trước tokenizer và output tách từ; khác notebook cũ. Phát lại mẫu CSV: train có tách từ 21 token, Flask nhập tay/RSS cùng 23 token chưa tách; checkpoint thật SHA 1b867443…f9da9. Chưa xác minh liên kết run với hash checkpoint và phiên bản Underthesea lúc train, nên chưa đổi cấu hình. Tập 1.981 mẫu được dùng eval mỗi epoch và chọn best model, không phải test độc lập. N05 vẫn chưa kiểm chứng. Giữ nguyên cả 9 hash source/ảnh M04/F04; không chạy lại 39/344 ở lượt này.


## Chọn cấu hình PhoBERT bằng validation — 06/12/2026

[Báo cáo chốt cấu hình](config-selection-20261206/report.md): checkpoint gốc/pth Flask trùng SHA đầy đủ1b867443…f9da9; safetensors và6assets ZIP export cũng trùng local. Chưa có trainer_state/môi trường gốc xác nhận run. Đã chạy đối chứng cùng1981mẫu validation tái lập: tắtUnderthesea macro-F1=0,87123005; bật8.3.0=0,97958573. Đây là phép chọn cấu hình, không phải test độc lập. Đã chọn bật, đồng bộ metadata/.env/.env.example và pin8.3.0; manual/RSS thật qua fixtureHTTP khớp token; cache cùngSQLite phân biệt chế độ và metadata mới. Mặc định sau chỉnh được xác nhận qua run.ps1 QA;56testsau sửađạt7,645s. ChưarestartFlaskchính. N05 vẫn chưa kiểm chứng, tậpRSSgoldcuối chưa có; giữhashM04/F04.


## PhoBERT triển khai thật và Excel gán nhãn RSS — 06/12/2026

[Báo cáo mới](rss-holdout-20261206/report.md): Flask chính5000 PID32956 khởi độngrun.ps1, checkpoint1b867443…f9da9, Underthesea8.3.0bật,localtokenizer/max256. Manual vàRSSthật cùng17token/nhãn, cache dùngpipeline91471c36…. Vùngholdouttrước0mẫu; thu7feedHTTP200được300mục. Loại8trùngURL, tách2gầntrùngRSS; còn290tiêuđề30/11–06/12từ4nguồn. Ràvới9903finaltexts+10036rawURLs; thiếumanifesttrain/val gốc, khôngbảođảm hếttrùngnghĩa. XuấtExcel3sheetkhôngnhãnmôhình, command/scriptđánhgiásauhumanlabels;18testhợpđồng/tiềnxửlýđạt, gatefiletrốngexit2. ChưađánhgiáchấtlượngRSS, N05vẫnchờ; macro.97959giữởvalidationchọncấuhình. M04/F04hashesgiữnguyên.
