# Truy vết EDA → train → Flask từ notebook mới — 06/12/2026

## Kết luận riêng

1. **Notebook mới có dùng Underthesea trước tokenizer.** Cell 8 gọi `word_tokenize(..., format="text")` trên toàn bộ cột `text`; output `df.head()` cell 9 đã tách từ; cell 13 tokenizes chính cột đó. Đây là bằng chứng mạnh hơn import hoặc quan sát dấu gạch dưới. Flask hiện không tách từ, vì vậy không khớp pipeline trong notebook mới này. **Chưa xác minh đầy đủ notebook/run này đã xuất checkpoint SHA 1b867443…f9da9 đang chạy**, cũng chưa biết phiên bản Underthesea của lần train; không đổi cấu hình ở lượt điều tra này. Nếu xác nhận checkpoint thuộc lần train này, cấu hình phù hợp là làm sạch → Underthesea đúng một lần → tokenizer, giữ gạch dưới sinh ra và không clean lại sau tách từ. Chưa có căn cứ để khẳng định checkpoint này được train không tách từ.
2. **Chưa có tập test độc lập.** 1.981 mẫu tên `test_dataset` được dùng làm `eval_dataset` mỗi epoch và để chọn best model (`load_best_model_at_end=True`). Vì vậy chúng là tập đánh giá/chọn mô hình, không phải holdout độc lập. Không tính hoặc công bố macro-F1 trên chúng dưới nhãn test độc lập. Kết quả lưu trong notebook (accuracy 0,979808…, macro-F1 làm tròn 0,98) là kết quả đã lưu của tập dùng chọn mô hình, chưa phải kết quả đánh giá pipeline Flask hiện tại.

## Tệp và mối liên hệ

| Tệp | SHA-256 |
|---|---|
| `D:/2_0_model_prototyping_ipynb (1).ipynb` | `7794cc827e5c301b6144389ad1e76a11f685a79a516b605136de436051335f69` |
| `D:/Sentiment VietNam/outputs_text_eda/text_preprocessing_eda.ipynb` | `8e84a42b57003be2a627751bcc800cd9cbcfb2d800b52cd6856ffd865e840f52` |
| `D:/Sentiment VietNam/final_dataset.csv` | `24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf` |

Notebook train mới khác notebook cũ được metadata dự án trỏ tới (`D:/Sentiment VietNam/2_0_model_prototyping_ipynb.ipynb`). Kết luận cũ dựa trên file cũ không mô tả được bước Underthesea trong file mới. Không sửa metadata âm thầm vì nó cũng tham gia version/cache signature.

CSV có 9.903 dòng: negative 2.022, neutral 4.397, positive 3.484. Số lượng, nhãn, hàng đầu khớp output notebook, nhưng chưa có hash dataset ghi tại thời điểm train để xác minh đồng nhất toàn bộ dữ liệu/đúng thứ tự khi chia tập. Notebook đã xóa execution_count, nhưng còn output downstream: văn bản tách từ, map 7.922/1.981, train 2.973 bước/3 epoch, bảng validation loss và thông báo export. Không đánh đồng execution_count rỗng với chưa chạy; đồng thời output notebook không phải manifest gắn hash checkpoint.

## Một tiêu đề đi hết chuỗi

Mẫu CSV index 1210 (dòng 1212, tính cả header), nhãn 2 = positive; tìm thấy ở raw_dataset.csv index 1211/dòng 1213.

| Chặng | Mã/field | Chuỗi thực tế hoặc quy tắc |
|---|---|---|
| EDA đọc đầu vào | cell 4: `title` đổi tên `text` | Tiêu đề raw bên dưới |
| EDA làm sạch | cell 8: `clean_text`; cell 10: `text_clean` | HTML entity → NFC → ký tự ẩn/control/HTML → URL/email → gạch dưới đầu vào → dấu câu lặp/khoảng trắng; mẫu này không đổi |
| EDA xuất | cell 24: `text_clean` đổi thành `text`, giữ `label` | Chuỗi CSV bên dưới; stopwords chỉ phục vụ EDA, không nằm trong cột xuất |
| Train đọc | cell 5, 7 | Đọc `final_dataset.csv`, giữ `text,label` |
| Train tách từ | cell 8 | `df["text"].apply(lambda s: word_tokenize(s, format="text"))` |
| Train chọn cột/chia tập | cell 11, 12 | `text_col="text"`, astype(str); test_size=0.2, stratify=label, random_state=42 |
| Ngay trước tokenizer | cell 13: `tokenizer_function(x)` | `x[text_col]` chính là cột đã tách từ, không clean lại |
| Tokenizer train | cell 13 | vinai/phobert-base; truncation=True, padding=False, max_length=256; DataCollatorWithPadding ở batch |
| Nhãn | cell 14 và config local | 0 negative, 1 neutral, 2 positive |

Raw/EDA/CSV:

> Chứng khoán ngày 11/2: FPT, HPG tăng trở lại, VN-Index chốt phiên trong sắc xanh

Sau chạy đúng câu lệnh cell 8 với Underthesea **8.3.0 hiện cài**, ngay trước hàm tokenizer cell 13:

> Chứng_khoán ngày 11/2 : FPT , HPG tăng trở_lại , VN-Index_chốt phiên trong sắc xanh

Đây là phát lại bước tiền xử lý, không phải bản ghi token lịch sử khi train. Notebook cài Underthesea không ghim phiên bản. Mẫu đầu CSV phát lại thành `Fed hạ lãi_suất : Kênh đầu_tư nào hấp_dẫn ?`, khớp nguyên văn output cell 9. Các cell thực tế và output được trích ở [trace.json](api/trace.json); script chỉ thực thi assignment tách từ trên hai hàng và hàm tokenizer, không chạy pip/Trainer/train/ghi CSV của notebook.

## So sánh hai đường Flask bằng checkpoint thật

QA riêng khởi động bằng `run.ps1 -Python C:/Users/ASUS-PRO/AppData/Local/Temp/ai-stock-clean-20261206-f8de87d5/Scripts/python.exe -Port 5012`, Python 3.12.10, SQLite riêng; scheduler tắt. QA đã dừng sau phép đo. Không tác động Flask chính.

Checkpoint predictor thực sự nạp: `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`, SHA-256 **1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9**. Local PhobertTokenizer, weights_only=True, eval mode, max_length=256. `word_segmentation=False`, clean_text_v1. Đây là trạng thái quan sát thực, không chỉ đọc mặc định.

- Nhập tay: POST `/api/ai/sentiment/predict` → routes/intelligence.py:22 → predictor.predict → predict_batch.
- RSS: feed HTTP QA chứa đúng tiêu đề mẫu → parser RSS thật → portfolio_news_service.py:119 gọi predict_batch trên title gốc. Đây là RSS phát lại cục bộ, **không phải feed CafeF live**.
- Cả hai: predictor.py:142 gọi prepare_text; preprocessing.py:32–38 clean trước, nhánh segment=False; predictor.py:150 đưa chuỗi vào tokenizer. Không xóa gạch dưới sau tách từ khi nhánh đó được bật.

| Đường | Chuỗi ngay trước tokenizer | Số token không padding | Đối chiếu |
|---|---|---:|---|
| Train cell 8+13 phát lại với tokenizer local | Có tách từ như trên | 21 | Khác Flask |
| Nhập tay Flask thật | Nguyên chuỗi CSV đã sạch, chưa tách từ | 23 | Khớp RSS |
| RSS qua parser/predictor thật, nội dung QA | Cùng chuỗi nhập tay | 23 | Text, IDs và attention mask bằng nhập tay |

[comparison.json](api/comparison.json) chứa nguyên chuỗi, toàn bộ IDs/mask và phạm vi kết luận; [runtime-trace.json](api/runtime-trace.json) ghi tại lời gọi tokenizer thật. Mẫu dài kiểm tra 722 → 256 token; không dùng ba/vài mẫu sanity để đánh giá chất lượng hoặc chọn cấu hình.

Manual HTTP200; refresh RSS HTTP200, fetched=1/matched=1/analyzed=1; feed HTTP200. Dùng model thật ở cả hai đường; không gọi FHSC, không lấy lại BCTC, không chạy lại stock analysis. Thời gian status/nạp lần đầu 51,178s; nhập tay 0,212s; refresh 0,724s. Chi tiết ở [flows.json](api/flows.json). Đây là kiểm tra HTTP tích hợp, không phải lượt thao tác UI mới.

## Vì sao chưa đủ để đánh giá test độc lập

Cell 12 tạo 7.922 train / 1.981 test; cell 17 dùng chính test_dataset để eval theo epoch và chọn checkpoint tốt nhất. Cell 19 predict lại cùng tập. Output support: negative 404, neutral 880, positive 697. Dù tái tạo split random_state=42 thành công, tính độc lập với chọn mô hình vẫn không có. Không chia lại CSV rồi gọi đó là test độc lập.

Notebook cell 20 lưu pth/state_dict và export config/tokenizer; cell 22 zip lại loại bỏ pth và các checkpoint/training_args. Bằng chứng trước đã đối chiếu 201 tensor pth với safetensors local đều bằng nhau, nhưng hai file local bằng nhau không tự chứng minh chúng được xuất từ run notebook mới này.

## Cần bổ sung chính xác

**Để chốt Underthesea cho checkpoint đang chạy:** xác nhận/manifest từ lần train cuối gắn file `.pth` SHA đầy đủ trên với notebook mới và dataset dùng lúc train; ưu tiên thư mục export gốc có config/tokenizer, `trainer_state.json`/best_model_checkpoint và hash trọng số, hoặc hash safetensors export để đối chiếu tensor. Cung cấp phiên bản Underthesea của môi trường Colab (`pip freeze`/log cài đặt), cùng tokenizer assets hoặc revision dùng khi train. Chỉ một import, một dự đoán hợp lý hoặc tên file giống nhau không đủ. Không cần cung cấp khóa API.

**Để tính macro-F1 độc lập:** file holdout có nhãn người gán, ID và tiêu đề gốc, chưa tham gia train, eval từng epoch, tuning hoặc chọn checkpoint; kèm danh sách ID/split hoặc hash văn bản của train/validation và quy trình chia tập của run cuối để kiểm tra trùng/biến thể gần trùng. File `final_dataset.csv` hiện tại và 1.981 mẫu dùng chọn best model không thay thế bằng chứng này. Nếu trước đây chưa tách holdout độc lập, cần bộ đánh giá mới được gán nhãn độc lập, không dùng nhãn model tự dự đoán.

## Phạm vi phiên bản và bảo toàn

HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, working tree có nhiều chỉnh sửa chưa commit, ghi ở [git-status.txt](git-status.txt). Lượt này chỉ thêm script/bằng chứng và cập nhật báo cáo; không sửa source ứng dụng, metadata, checkpoint hay cấu hình Underthesea. Hash năm file sửa M04/F04 và bốn ảnh trước/sau vẫn khớp cả 9/9; [version.json](api/version.json). Không chạy lại toàn bộ 344 unittest hoặc 39 ca người dùng ở lượt truy vết này; giữ kết quả lịch sử riêng.
