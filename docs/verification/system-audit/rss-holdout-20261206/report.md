# PhoBERT trên Flask thật và tập RSS gán nhãn — 06/12/2026

## Cấu hình đã xác nhận từ tiến trình phục vụ web

Lúc kiểm tra ban đầu không có tiến trình lắng nghe cổng5000. Đã khởi động ứng dụng chính qua `run.ps1` (mặc định sharedvenv), không khởi động bản QA thay cho web. URL `http://127.0.0.1:5000`; PID **32956**, Python `C:\Users\ASUS-PRO\.venv\Scripts\python.exe`, repo `D:\Graduate project\Graduate project`, Vnstock6.0.1. Ứng dụng chính được giữ đang chạy sau bàn giao.

Predictor từ chính PID này xác nhận:

- Checkpoint `D:\Graduate project\Graduate project\ai\sentiment\models\phobert_finetuned\phobert_finetuned.pth`; SHA-256 **1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9**.
- Underthesea **8.3.0**, word_segmentation=True, clean_text_v1 → word_tokenize đúng một lần → local PhobertTokenizer, max_length256, truncation=True, model.eval/inference_mode theo predictor hiện có.
- Tokenizer local `D:\Graduate project\Graduate project\ai\sentiment\models\phobert_finetuned`; pipeline version `91471c36af3af9d0d2f1ccb77df57a086d53a9ec43ee47f2002ecf5e4a97afef`.

Bằng chứng thu tại loader và lời gọi tokenizer thật trong tiến trình web, không chỉ đọc metadata từ terminal. Observer chỉ ghi tiêu đề mẫu được chọn. [Runtime web](api/main-runtime.json), [trace](api/live-runtime-trace.json), [luồng HTTP](api/main-flows.json), [kết luận đối chiếu](api/live-proof.json), [manifest cuối](api/final-manifest.json).

Tiêu đề thật từ catalog RSS: “Khối ngoại bất ngờ quay lại mua ròng, một cổ phiếu ngân hàng được gom nhiều nhất” (VnEconomy, 2026-12-01T21:34:42+07:00). Nhập tay qua `/api/ai/sentiment/predict` và RSS qua PortfolioNewsService cho cùng chuỗi trước tokenizer, cùng17token nội dung và cùng nhãn. Cả hai đọc cùng pipeline mới. Refresh RSS sau đó có analyzed=0; các bản ghi sentiment cho đúng tiêu đề mang model_version mới, không dùng phiên bản cũ. Sample kiểm tra này được chặn khỏi tập đánh giá nếu xuất hiện trong pool mới. Không đưa nhãn/kết quả này vào Excel gán nhãn.

Các scheduler RSS/EOD vẫn hoạt động theo cấu hình người dùng. Trong log startup có lượt FHSC của EOD tự chạy; không tuyên bố toàn tiến trình có0requestFHSC. Bản thân probe cảm xúc và script thu RSS không gọi phân tích tài chính/FHSC.

## Pool RSS và rà trùng

Thư mục dành riêng ở lượt trước chỉ có README, **0 mẫu ban đầu**. Đã thu một lượt7feed công khai được cấu hình, tất cảHTTP200, không gọi predictor để thu hoặc chọn mẫu. Lưu nguyên XML và SHA của từng feed trong [raw](../config-selection-20261206/final-rss-holdout/raw); [log thu](api/harvest.json). Có **300 mục RSS /300 mục hợp lệ cấu trúc** ban đầu.

| Kết quả | Số mục |
|---|---:|
| Trùng URL trong RSS, loại | 8 |
| Gần trùng trong RSS, tách chờ rà lại | 2 |
| Trùng URL/tiêu đề train-validation được cung cấp | 0 |
| Đủ điều kiện gán nhãn sau sàng lọc | **290** |

Khoảng đăng của290mục: **2026-11-30T11:45:05+07:00 đến 2026-12-06T19:19:00+07:00**, giờ Việt Nam. Nguồn: CafeF100, Vietstock38, VnEconomy92, VnExpress60. Không ép phân bố ba lớp vì chưa có nhãn người gán.

Rà URL chuẩn hóa bằng helper hiện có (host/fragment/trackingquery); rà tiêu đề theo clean_text/NFC/casefold/khoảng trắng/dấu câu. So toàn bộ **9.903** dòng final_dataset (train+validation union), thêm **10.036URL raw**. Train/validation gốc thiếu manifestID/hash tại thời điểm train; vì vậy chỉ xác nhận phạm vi đối chiếu với file đã cung cấp, không khẳng định đồng nhất hoàn toàn dữ liệu lịch sử. Gần trùng: char_wb TF-IDF3–5, cosine≥0,90 hoặc SequenceMatcher≥0,90 trên5ứng viên gần nhất với tập train/validation; RSS so mọi mẫu đại diện trước đó. Đây là sàng lọc, chưa loại trừ mọi near-duplicate về nghĩa.

Phát hiện trong harness lúc đầu: CSV raw dùng delimiter khác mặc định nên URL chưa được đọc. Đã sửa nhận diện delimiter và **chỉ rà lại snapshot đã lưu, không tải feed lần hai**; số URL so sánh cuối là10.036. Giữ log gốc/rà lại riêng để minh bạch. [Summary cuối](api/screening-summary.json), [quyết định từng mục, lý do và bài đối chiếu](../config-selection-20261206/final-rss-holdout/screening-decisions.json). Hai mục gần trùng chưa tính vào290mẫu; cần chốt rà trùng trước nếu muốn đưa thêm, rồi cập nhật manifest có chủ đích trước đánh giá.

## File gán nhãn

File `outputs/rss-holdout-20261206/AI_Stock_RSS_gan_nhan.xlsx` có ba sheet:

1. **Gán nhãn**: đúng290ID duy nhất, các cột ID, Tiêu đề, Nguồn, Ngày đăng (GMT+7), URL, Nhãn người gán, Ghi chú. Dropdown ba nhãn **Tiêu cực / Trung tính / Tích cực**, nhãn và ghi chú ban đầu trống. Ngày là giá trị ngày Excel, URL gốc là native hyperlink; giữ nguyên tiêu đề. Header/ID/tiêu đề được cố định khi cuộn.
2. **Hướng dẫn**: quy tắc tiêu đề nhiều doanh nghiệp, trái chiều, thiếu ngữ cảnh; dùng ghi chú “RÀ LẠI” và không ép Trung tính. Mapping0negative/1neutral/2positive đã xác minh từ notebook/config. Chưa tìm thấy cẩm nang gán nhãn gốc chi tiết; diễn giải thao tác trong file được ghi là đề xuất cần thống nhất, không giả định đó là protocol gốc.
3. **Rà trùng**:10mục đã loại/tách, với lý do và bài đối chiếu. Không dùng sheet này để tính F1.

Không hiển thị dự đoán, xác suất hoặc nhãn PhoBERT cũ ở bất kỳ sheet nào; không có sheet model ẩn. Đã đọc lại XLSX để kiểm290ID/nguồn/tiêu đề/URL và toàn bộ nhãn trống. Render và mở cả3sheet để rà hình ảnh. Đã kiểm font/style, cấu trúc XML, thứ tự hyperlink, formula errors và native300URLlinks. Helper font mặc định ban đầu lỗi os.fchmod trên Windows; chạy lại bằng shim trong bộ nhớ, không sửa thư viện dùng chung. [Workbook checks](api/workbook-check.json), [style check](logs/workbook-style-check.log), [formula check](logs/workbook-formula-check.log), [XML order](logs/workbook-order-check.log). Không kiểm thao tác nhập trực tiếp trong Excel desktop; saved validation/panes/links được kiểm cấu trúc.

## Lệnh đánh giá sau khi gán nhãn

Chạy tại repo trong PowerShell:

```powershell
& "$env:USERPROFILE\.venv\Scripts\python.exe" .\scripts\evaluate_phobert_rss.py --input ".\outputs\rss-holdout-20261206\AI_Stock_RSS_gan_nhan.xlsx"
```

[Lệnh sẵn để sao chép](../../../../outputs/rss-holdout-20261206/LENH_DANH_GIA.txt); [script](../../../../scripts/evaluate_phobert_rss.py). Manifest khóa290ID, nguồn, tiêu đề, ngày/URL, hash predictor/preprocessor/metadata/tokenizer và model runtime ở [evaluation-manifest.json](../config-selection-20261206/final-rss-holdout/evaluation-manifest.json).

Script kiểmIDthiếu/trùng/lạ, tiêu đề/nguồn/URL bị thay, nhãn trống hoặc không hợp lệ và ghi chú còn chờ rà lại trước khi nạp model. Sau đó phải khớp checkpoint/pipelineversion/Underthesea8.3.0/256token với bản triển khai đã khóa. Gọi đúng get_sentiment_predictor hiện có, không gọi FHSC/RSS/BCTC. Xuất `metrics.json` (support, macro-F1, precision/recall/F1 từng lớp), `confusion_matrix.csv` (hàngthật/cộtdựđoán, tênnhãn), `predictions.csv`, `errors.csv`. Không bỏ mẫu chưa phân loại hoặc thay neutral. Nếu cần loại mẫu mơ hồ, người chốt phải duyệt ID/lý do và cập nhật manifest trước, không loại sau khi xem lỗi mô hình.

**Lượt này chưa chạy đánh giá chất lượng RSS.** Chạy `--validate-only` trên file nhãn trống trả exit2 như mong đợi, trước khi nạp predictor. 18testhợp đồng/tiềnxửlý đạt, chỉ dùng fixture tổng hợp cho logic đánh giá, không coi là quality score. [Log test](logs/evaluation-contract-tests.log), [gate nhãn trống](logs/blank-label-validation.log). Không chạy lại toàn bộ344test/39case.

## Validation dùng để chọn cấu hình

Giữ riêng kết quả **macro-F1=0,9795857259 (0,97959)** trên1.981validation tái lập dùng chọn bật Underthesea ở lượt trước. Đây **không phải** F1 độc lập của290RSSchưa gán nhãn. Ca chất lượng độc lập N05 tiếp tục chưa kiểm chứng.

HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, workingtree có sửa chưa commit. Giữ9/9hash mã/ảnh M04/F04. File chính thêm: `scripts/evaluate_phobert_rss.py`, `tests/test_phobert_rss_evaluation.py`, Excel/lệnh và raw/manifest/các bằng chứng. Không thay checkpoint, công thức điểm, logic giá/YoY hoặc dữ liệu tài chính đã đối chiếu. Ứng dụng chính PID32956 ởcổng5000đang chạy.
