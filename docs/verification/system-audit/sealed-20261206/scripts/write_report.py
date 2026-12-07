import json,hashlib,subprocess,re
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(r'D:\Graduate project\Graduate project');OUT=Path(__file__).resolve().parents[1];load=lambda n:json.loads((OUT/n).read_text(encoding='utf-8'))
trace=load('api/runtime-trace.json');status=load('api/predictor-status.json');call=next(x for x in trace if x['kind']=='torch.load');loaded=next(x for x in trace if x['kind']=='loaded');token=[x for x in trace if x['kind']=='tokenizer_call'];assert call['weights_only'] is True
h=hashlib.sha256()
with Path(call['path']).open('rb') as f:
 for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
assert h.hexdigest()==status['checkpoint_sha256'];assert loaded['max_length']==256 and loaded['mapping']=={'0':'negative','1':'neutral','2':'positive'};assert not status['word_segmentation'];assert loaded['model_training'] is False
seal=load('version-seal.json');previous=json.loads((ROOT/'docs/verification/system-audit/manifest-final.json').read_text(encoding='utf-8'));expected=set(json.loads((ROOT/'docs/verification/system-audit/fixes-20261203/manifest.json').read_text(encoding='utf-8'))['changed_files_sha256']);delta=[]
for name,oldhash in previous['source_sha256'].items():
 p=ROOT/name
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=oldhash:delta.append(name)
seal.update(sealed_at=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),changes_since_previous_source_manifest=delta,unexpected_source_changes=[n for n in delta if n not in expected],runtime_checkpoint_path=call['path'],checkpoint_sha256=h.hexdigest(),pipeline_version=status['model_version']);assert seal['unexpected_source_changes']==['requirements.txt']
(OUT/'version-seal.json').write_text(json.dumps(seal,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'git-status-final.txt').write_text(subprocess.check_output(['git','status','--porcelain=v1','-uall'],cwd=ROOT,text=True,encoding='utf-8'),encoding='utf-8')
text=f'''# Chốt bằng chứng phiên bản và PhoBERT — 06/12/2026

## Phiên bản đã chốt

- HEAD: `{seal['git_head']}`; nhánh `{seal['branch']}`; **còn thay đổi chưa commit**. Không tạo commit mới trong lượt này.
- Dấu vân tay bản sửa M04/F04: `{seal['validated_display_fingerprint']}`. Năm file được kiểm thử và bốn ảnh trước/sau không đổi. So với manifest nguồn trước đó, còn requirements.txt thay đổi ngày04/12 lúc13:15, sau lượt kiểm thử. Đây là khác biệt cần giữ riêng, không coi kết quả39ca trước là lượt chạy mới trên dependency hiện tại. [Diff dependency](requirements-diff.txt) và [package thực cài](api/packages.json).
- [Manifest chốt](version-seal.json), [toàn bộ trạng thái chưa commit tại thời điểm chốt](git-status.txt), [trạng thái sau khi thêm tài liệu bằng chứng](git-status-final.txt), [thống kê diff tracked](git-diff-stat.txt). `??` là file chưa được Git theo dõi; số đường dẫn bao gồm nhiều ảnh/log/tài liệu, không phải số file logic ứng dụng được sửa.
- Giữ nguyên kết quả lần kiểm thử gần nhất: **38/39 ca người dùng đạt, 0 lỗi, 1 chưa kiểm chứng; 344 unittest đạt**. Lượt này không chạy lại toàn bộ39ca người dùng; unittest được chạy lại riêng và bổ sung kết quả khi hoàn tất. Không đổi bằng chứng cũ thành số liệu mới. Chỉ thực hiện kiểm tra tính toàn vẹn, truy vết pipeline và suy luận minh họa mới.

| Ca | Mã / ngày dữ liệu | Mong đợi | Trước / sau |
|---|---|---|---|
| M04 | PVD, 01/12/2026 | Đã chạy nhưng không kích hoạt phải phân biệt với hành động WATCH | “Theo dõi” → “Không có tín hiệu kích hoạt” |
| F04 | PVD, giá 20/11/2026, BCTC Q3/2026 | Nhận xét và dải điểm cùng dùng component cơ bản hiện hành | Nhận xét 28, dải điểm 51 → cả hai 51/100 |

Ảnh gốc được giữ nguyên tại [M04 trước](../fixes-20261203/images/M04-before.png) / [M04 sau](../fixes-20261203/images/M04-after.png), [F04 trước](../fixes-20261203/images/F04-before.png) / [F04 sau](../fixes-20261203/images/F04-after.png). Hash từng ảnh có trong manifest chốt; viewport 1440×900, M04 scroll0 và F04 scroll381 như báo cáo kiểm thử.

## Checkpoint và pipeline thực sự chạy trong Flask

Khi bắt đầu kiểm tra không có Flask nghe ở cổng5000/5012. Đã khởi động Flask QA mới qua `run.ps1 -Port5012`, SQLite riêng, tắt scheduler RSS/EOD; sau kiểm tra đã dừng riêng QA. Đây là **Flask chạy thật mới trong môi trường dự án**, không phải lời khẳng định rằng tiến trình web cũ vẫn đang chạy. Đặt biến đường dẫn trọng số rõ ràng tới đúng file mặc định đã kiểm chứng, không chọn trọng số thay thế và không sửa .env.

| Mục | Quan sát thực tế |
|---|---|
| PID / Python | {loaded['pid']} / `{load('api/runtime.json')['python']}` |
| File được `torch.load` mở | `{call['path']}` |
| SHA-256 tính độc lập trên file và từ predictor | `{h.hexdigest()}` — khớp nhau |
| Kiến trúc | AutoModelForSequenceClassification từ config local / RobertaForSequenceClassification |
| Tokenizer | `{loaded['tokenizer_class']}`, đường dẫn `{loaded['tokenizer_path']}`; cấu hình gốc vinai/phobert-base |
| Thứ tự nhãn | 0=negative=Tiêu cực; 1=neutral=Trung tính; 2=positive=Tích cực; config.id2label khớp metadata |
| Tiền xử lý | clean_text_v1; hàm clean_text phiên bản notebook-clean-v1 |
| Underthesea | **Không bật** trong tiến trình này. Nhánh có hỗ trợ word_tokenize(cleaned,format="text") nhưng không có bằng chứng train checkpoint dùng tách từ, nên không đổi mặc định |
| Tokenizer kwargs thực tế | truncation=True, padding=True, max_length=256 |
| Độ dài thật | Mẫu ngắn {token[0]['actual_nonpadding_lengths'][0]} token; mẫu dài trước cắt {token[1]['untruncated_lengths'][0]} token, sau cắt {token[1]['actual_nonpadding_lengths'][0]} token, tính cả special tokens |
| Trạng thái mô hình | eval(): model.training=False; inference_mode() theo loader hiện tại; weights_only=True, strict=True theo mã nguồn |
| Phiên bản pipeline | `{status['model_version']}` |

`status.labels` là danh sách sắp xếp chữ cái, **không phải thứ tự đầu ra logits**; thứ tự đúng lấy từ mapping 0/1/2 đã ghi ở trên. AutoConfig/AutoTokenizer dùng local_files_only=True, không tải model.safetensors để thay checkpoint. Tokenizer/config được băm trong [lineage](api/evaluation-lineage.json).

Thứ tự thực tế: tiêu đề gốc → giải mã HTML entity → NFC → bỏ ký tự ẩn/control/thẻ HTML → URL/email thành placeholder → thay gạch dưới đầu vào → chuẩn hóa dấu câu lặp/khoảng trắng → **bỏ qua Underthesea vì đang tắt** → tokenizer → mô hình. Không lọc stopwords hoặc chạy EDA/CSV trong suy luận. Nếu bật tách từ ở cấu hình khác, code chỉ tách sau clean và không clean lần nữa; trạng thái đó chưa được đánh giá ở lượt này.

Đã gọi đúng `/api/ai/sentiment/status` và `/api/ai/sentiment/predict`: mẫu tài chính ngắn, mẫu dài để xác nhận cắt256 và mẫu chỉ chứa HTML/ký tự ẩn. Mẫu rỗng sau clean trả `classified=false`, không gán trung tính. [HTTP/đầu ra](api/predictions-smoke.json), [trace trong PID Flask](api/runtime-trace.json), [status](api/predictor-status.json), [log](logs/runtime-probe.log).

Script quan sát chỉ nằm trong thư mục bằng chứng, chạy qua PYTHONPATH của tiến trình QA; không sửa predictor, model/tokenizer hay kết quả trả về. Wrapper giữ chữ ký torch.load để không làm thay đổi nhánh weights_only. Một trace thử đầu được giữ riêng trong logs; các kết luận trên dựa trace cuối đã kiểm tra. Mẫu minh họa không có nhãn chuẩn độc lập nên **không tính accuracy/F1**.

## Những bằng chứng đánh giá đã tìm được

[Danh mục và nội dung ô notebook liên quan](api/evaluation-lineage.json) ghi tìm kiếm trong model_prepare, ai, tests, scripts, docs; các dự đoán QA/fixture được phân biệt với nhãn thật.

1. Notebook cũ trong repo có split20%, seed42, classification_report và hình confusion matrix test đã lưu. Báo cáo in 2.008 mẫu, các tên positive/neutral/negative có support408/896/704, macro-F1 làm tròn0,97. Tên positive/negative in đảo so với mapping hiện tại; không có hash dataset/split hoặc hash checkpoint nối với output đó. [Hình cũ trích nguyên từ output](old-test-plot-cell17-2.png) **chưa xác minh thuộc checkpoint hiện tại**, không được dùng làm ma trận của model đang chạy.
2. CSV ngoài repo `D:/Sentiment VietNam/final_dataset.csv` có9.903 mẫu, cột text/label: 0=2.022,1=4.397,2=3.484; SHA `24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf`. Đây là dataset chung, không phải tập test độc lập. Chia lại20% sẽ ra1.981 mẫu, khác report2.008, và không chứng minh mẫu chưa dùng train/tuning.
3. Notebook ngoài repo đã sửa mapping/đọc cột text nhưng các ô đánh giá không có output. Không có ID danh sách train/validation/test, file dự đoán từng mẫu kèm gold hoặc ma trận số gắn SHA checkpoint hiện tại.
4. `D:/Sentiment VietNam/phobert_finetuned.pth` có SHA `2d6a8fa589d4f44d982a622a297a88ae19b0def286433d1f2440962ff01e9bd3`, khác file triển khai. `D:/phobert_finetuned.pth` khớp file triển khai. Bằng chứng trước và hash các file ngoại vi đã được kiểm tra lại, không chỉ kế thừa kết luận cũ.

**Đánh giá checkpoint** đòi hỏi tập test độc lập và cách token hóa đúng lần train. **Đánh giá pipeline triển khai** phải chạy raw text có nhãn thật qua chính clean/tách từ/tokenizer/predictor hiện tại. Một checkpoint có kết quả tốt ở văn bản đã xử lý sẵn không tự chứng minh toàn bộ pipeline hiện nay. Lượt này chỉ xác minh được pipeline hoạt động và nguồn trọng số, chưa xác nhận chất lượng tổng quát.

Ca N05 giữ **CHƯA KIỂM CHỨNG**: n_test_verified, macro-F1, precision/recall/F1 từng lớp và confusion_matrix đều null. Không tạo nhãn đáp án từ dự đoán, không chia lại dataset rồi gọi là test độc lập, không nêu ví dụ “dự đoán sai” khi chưa có gold đáng tin cậy.

## File cần cung cấp từ lần train cuối

| File đề nghị | Nội dung tối thiểu / dùng để xác minh |
|---|---|
| `heldout_test.csv` hoặc `test.jsonl` | ID ổn định, raw_text/tiêu đề gốc, nhãn người gán0/1/2; nếu train dùng text đã clean/segment thì thêm cột tương ứng. Dùng làm gold và chạy predictor triển khai |
| `split_manifest.json` cùng `train_ids.csv`, `validation_ids.csv`, `test_ids.csv` | SHA dataset, ID/hash các split, thời điểm/seed/cách chia; SHA checkpoint `{h.hexdigest()}` và bản export tương ứng. Chứng minh test thuộc đúng lần train và không dùng train/tuning |
| `train.csv` / `validation.csv` hoặc danh sách hash nội dung chuẩn hóa | Đối chiếu ID và SHA-256 raw/clean text để phát hiện trùng train↔validation↔test; thống kê near-duplicate/tiêu đề gần giống theo quy tắc công bố trước. Không chỉ so seed |
| Notebook/script train cuối và `training_config.json` | Mapping nhãn, checkpoint/tokenizer revision/assets, cleaner chính xác, Underthesea bật/tắt và phiên bản, max_length, thay đổi dữ liệu. Phân biệt đánh giá weights với pipeline hiện tại |
| Nếu muốn dùng kết quả cũ: `test_predictions.csv`, `metrics.json`, `confusion_matrix.json` | ID, y_true do người gán, y_pred/logits; thứ tự nhãn của ma trận; hash checkpoint/dataset/split và preprocessing signature. Dùng tái tính và đối chiếu báo cáo cũ. Không bắt buộc phải có metrics cũ nếu cung cấp đủ gold/split để chạy lại |

Khi có đủ dữ liệu: kiểm tra ID giao nhau, exact duplicate theo raw và clean text, near-duplicate theo phương pháp định trước; báo số mẫu loại/giữ trước khi tính. Chạy chính predictor hiện tại, báo support từng lớp, precision/recall/F1, macro-F1, ma trận nhãn Tiêu cực/Trung tính/Tích cực và các sai dự đoán gắn ID. Hiện **chưa thực hiện** kiểm tra trùng train/test vì thiếu danh sách split/nội dung train-val có liên hệ chứng minh được.
'''
(OUT/'report.md').write_text(text,encoding='utf-8')
main=ROOT/'docs/verification/system-audit/report.md';body=main.read_text(encoding='utf-8');marker='## Chốt phiên bản và kiểm tra PhoBERT — 06/12/2026'
if marker not in body:
 body+='\n\n'+marker+'\n\nGiữ kết quả đã kiểm chứng 38/39 ca người dùng, 0 lỗi, 1 chưa kiểm chứng và 344 unittest; lượt chốt không chạy lại toàn bộ test. Commit và thay đổi chưa commit, hash bốn ảnh M04/F04, truy vết checkpoint/tokenizer trong Flask thật, bằng chứng đánh giá cũ và danh sách file còn thiếu ở [báo cáo chốt](sealed-20261206/report.md) và [manifest](sealed-20261206/version-seal.json). Ca N05 vẫn chưa kiểm chứng; không lấy kết quả notebook cũ làm chất lượng checkpoint hiện tại.\n';main.write_text(body,encoding='utf-8')
for report in [main,OUT/'report.md']:
 for label,target in re.findall(r'\[([^\]]*)\]\(([^)]+)\)',report.read_text(encoding='utf-8')):
  if not target.startswith(('http:','https:','#','/')):assert (report.parent/target).exists(),target
print('Seal report ready; observed torch.load weights_only',call['weights_only'],'long input',token[1]['untruncated_lengths'],'->',token[1]['actual_nonpadding_lengths'])
