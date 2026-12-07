# Chốt cấu hình PhoBERT bằng đối chứng validation — 06/12/2026

## Hai kết luận về checkpoint

**Hai file trùng byte:** `D:/phobert_finetuned.pth` và file predictor Flask thực sự nạp `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth` đều có SHA-256 `1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9` (540.087.683 byte). Đã tính lại hash trong lượt này và xác nhận từ Flask QA qua run.ps1. Không thay trọng số.

**Chưa có liên kết run–export được xác minh đầy đủ:** tìm thêm `D:/Graduate project/phobert_model.zip` (SHA `70c20b2e1f29179359004def37280ed8bdc22268d44638ed1173c662abef6ee8`). Safetensors trong ZIP trùng nguyên byte local (`64c6567d051954a1c3a033dbe5ab29a0e430e177910928d15987df0561aa1db4`); cả sáu assets config/tokenizer trùng hash. Bằng chứng trước đã đối chiếu 201 tensor local safetensors/pth đều bằng nhau. Đây là chuỗi đối chiếu trọng số và assets export, không tự tạo ra run ID hoặc manifest gắn notebook với export.

Notebook mới có word_tokenize trước tokenizer, output tách từ, bảng validation loss 0,173369 / 0,182531 / 0,127592, load_best_model_at_end=True và lệnh lưu trainer.model.state_dict. Chưa tìm thấy trainer_state.json/best_model_checkpoint của đúng PhoBERT này, hash xuất tại thời điểm train hay pip freeze gốc. trainer_state thuộc mô hình FinBERT khác đã loại khỏi bằng chứng. ZIP không chứa các checkpoint, training_args hoặc pth; vì vậy không thể đọc log best model từ ZIP. Export config ghi transformers4.57.1; phiên bản Underthesea lúc train chưa biết. Hai notebook D:/ root có output tương ứng là bằng chứng hỗ trợ, không phải chứng minh cryptographic cho lịch sử run. [Provenance chi tiết](api/provenance.json).

## Phép so sánh được thực hiện

Dùng chính checkpoint trên và **cùng 1.981 mẫu validation tái lập** từ final_dataset.csv SHA `24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf`: train_test_split(test_size=.2,stratify=label,random_state=42), giữ nguyên thứ tự. Support negative404, neutral880, positive697, khớp output notebook. Tập này đã tham gia eval mỗi epoch/chọn best model; không coi là test độc lập, cũng không khẳng định split lịch sử được xác thực bằng manifest. Hai chế độ chỉ khác bước tách từ; dùng cùng model/tokenizer instance và trọng số, clean_text_v1, max_length256, truncation=True, padding batch, batch8, CPU2threads, eval/inference_mode. Không dùng cache nhãn trong phép đo, không train/tune weights.

| Cấu hình | Macro-F1 | F1 negative | F1 neutral | F1 positive | Accuracy | Số sai | Thời gian |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tắt Underthesea | 0.87123005 | 0.85565670 | 0.86744433 | 0.89058914 | 0.87279152 | 252 | 107.602s |
| Bật Underthesea8.3.0 | 0.97958573 | 0.97662977 | 0.97711670 | 0.98501071 | 0.97980818 | 40 | 100.243s |

Đây là **phép chọn cấu hình triển khai**, không phải ước lượng macro-F1 độc lập. Macro-F1 tăng 10.83557 điểm phần trăm. Accuracy khi bật đúng 0,9798081776880363 như output notebook; điều này củng cố tính phù hợp, không thay thế run manifest. Chưa chứng minh không có rò rỉ ngữ nghĩa/near-duplicate; kiểm tra casefold/NFC/khoảng trắng có 0 văn bản trùng chính xác giữa train/validation tái lập.

Confusion matrix, hàng=nhãn thật/cột=nhãn dự đoán, thứ tự negative / neutral / positive:

```text
Tắt: [[329, 73, 2], [36, 818, 26], [0, 115, 582]]
Bật: [[397, 7, 0], [12, 854, 14], [0, 7, 690]]
```

[Metrics đầy đủ precision/recall/F1](api/metrics.json), [split và phiên bản](api/split.json), [dự đoán từng mẫu khi tắt](api/underthesea_off-predictions.json), [khi bật](api/underthesea_on-predictions.json), [log đo](logs/validation.log), [script tái lập](scripts/compare_validation.py). Đây là kết quả vừa chạy, không sao chép metric notebook.

## Cấu hình triển khai đã chọn và kiểm chứng

**Bật Underthesea8.3.0**. Đã đồng bộ `word_segmentation=true` trong metadata, `.env` và `.env.example`; ghim requirements từ khoảng phiên bản sang `underthesea==8.3.0`. Metadata ghi rõ lựa chọn dựa trên validation, historical_underthesea_version_verified=False và training_run_checkpoint_link_verified=False. Không giả lập rằng phiên bản8.3.0 là phiên bản train gốc.

Luồng: tiêu đề gốc → clean_text (HTML entity/NFC/ẩn-control/HTML/URL-email/gạch dưới đầu vào/dấu câu/khoảng trắng) → word_tokenize(format="text") đúng một lần → tokenizer **local** → tối đa256 token. Gạch dưới do tách từ được giữ; không gọi clean sau segmentation. Giữ nhãn0negative/1neutral/2positive, .pth, architecture, giá/tài chính và điểm số.

QA Flask thực tế khởi động qua run.ps1 với Python3.12.10 clean venv đã cài ở lượt trước, torch2.15.0, transformers4.57.6, Underthesea8.3.0. Không cài lại toàn bộ môi trường ở lượt này. Ba tiêu đề được nhập tay và đưa qua RSS XML HTTP cục bộ, parser/predictor thật ở cả hai chế độ. RSS giả lập này chỉ kiểm tra tích hợp, không có vai trò test chất lượng cuối.

- Cả3mẫu/mỗi chế độ có chuỗi và token nội dung/manual–RSS bằng nhau. Mẫu thứ2 có độ dài padding khác giữa nhập một tin và batchRSS; đây là padding hợp lệ, không phải lệch token nội dung. [Chi tiết vectors](api/flask-two-modes.json).
- Mẫu từ CSV: `Chứng khoán ngày 11/2: FPT, HPG tăng trở lại, VN-Index chốt phiên trong sắc xanh` → `Chứng_khoán ngày 11/2 : FPT , HPG tăng trở_lại , VN-Index_chốt phiên trong sắc xanh`. Token thực khi bật là21, khi tắt23. Cấu hình mặc định sau sửa (không truyền override) đã có chuỗi, toàn bộ input_ids và attention_mask bằng hàm tokenizer notebook được phát lại với assets local: [bằng chứng](api/selected-config-proof.json).
- Mẫu dài bị cắt về256 token; model.eval và torch.inference_mode vẫn dùng trong predictor.
- Trên **cùng SQLite QA**, chạy off → dừng Flask → on: trước nạp model không hiển thị nhãn cũ; refresh phải phân loại3bài theo version mới, refresh tiếp theo analyzed=0. Cả model_version và cache_signature khác giữa hai chế độ. Sau đổi metadata, phiên bản mới là `91471c36af3af9d0d2f1ccb77df57a086d53a9ec43ee47f2002ecf5e4a97afef`, khác cả hai phiên bản cũ. Không cần xóa lịch sử/cacheSQLite; cơ chế hiện có đã phân biệt config/model/preprocessor/Undertheseaversion.
- QA mặc định sau chỉnh `.env` được xác nhận word_segmentation=True, checkpoint hash giữ nguyên; manual/RSS đềuHTTP200. [Flows cuối](selected-default/api/flows.json), [token trace thực](selected-default/api/runtime-trace.json), [log](logs/selected-default.log).
- Bộ56test liên quan đạt trước chọn (10,133s) và sau chỉnh (7,645s): [log sau](logs/targeted-after-selection.log). Không chạy lại344test/toàn bộ39ca. Không dùng FHSC, không đụng DB cá nhân. Cả3tiến trình QA đã dừng; Flask chính đang mở trước thay đổi **chưa được restart**, cần dừng đúng tiến trình rồi chạy lại run.ps1 để nạp .env mới.

## Tập RSS đánh giá cuối và bằng chứng còn thiếu

Không dùng RSS cuối để chọn cấu hình. [Vùng dành riêng](final-rss-holdout/README.txt) hiện chỉ có đặc tả, **chưa có dữ liệu gold**, không phải dataset đã được đánh giá. Không chuyển 1.981 mẫu validation hoặc3tin RSS giả lập sang làm test độc lập.

Cần: tập RSS/tiêu đề mới có nhãn con người, ID, URL, ngày đăng, tiêu đề gốc và quy trình gán nhãn/phân xử; xác nhận chưa dùng train/validation/tuning/chọn checkpoint/cấu hình. Đối chiếu trùng chính xác và gần trùng với train+validation, khóa hash/manifest và nhãn trước khi đánh giá cuối. Giữ riêng gold cuối; không dùng nhãn PhoBERT làm đáp án. Vẫn cần trainer_state/best-checkpoint manifest và metadata môi trường gốc nếu muốn xác nhận chính xác lịch sử train, nhưng lựa chọn triển khai ở lượt này đã có căn cứ validation công khai.

## Phiên bản và file sửa

HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, working tree chưa commit giữ nguyên các thay đổi khác. File chính: `ai/sentiment/phobert_metadata.json`, `requirements.txt`, `.env.example`, `README.md`; `.env` chỉ đổi cờ segmentation và vẫn bị gitignore. Bằng chứng/script ở thư mục báo cáo này, cập nhật báo cáo tổng/handoff. Không lưu nội dung .env hoặc credential trong bằng chứng. Metadata trước chỉnh ở [metadata-before.json](api/metadata-before.json). [Manifest cấu hình đã chốt](api/frozen-deployment.json), [git status](git-status.txt). Giữ9/9hash mã và ảnh M04/F04. Các báo cáo provided-train/repro trước đây giữ nguyên như lịch sử điều tra, được cập nhật kết luận bằng báo cáo này.
