from pathlib import Path
import re,json
OUT=Path(__file__).resolve().parents[1];p=OUT/'report.md';s=p.read_text(encoding='utf-8')
start=s.index('## PhoBERT:');end=s.index('## Bằng chứng',start)
s=s[:start]+'''## PhoBERT: đánh giá độc lập còn thiếu bằng chứng gì?

Checkpoint đang dùng là `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`, SHA-256 `1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`. Metadata/config xác nhận 0 = negative, 1 = neutral, 2 = positive; max_length = 256, clean_text_v1, word_segmentation = false. Giữ nguyên pipeline này. [Bằng chứng chi tiết](api/phobert-evaluation-audit.json).

| Bằng chứng tìm được | Kết quả đối chiếu | Có dùng để báo đánh giá checkpoint hiện tại không? |
|---|---|---|
| Dataset/test trong repo | Không có CSV hoặc bản test độc lập có nhãn | Chưa đủ |
| `D:/Sentiment VietNam/final_dataset.csv` | Có 9.903 mẫu, cột text/label; nhãn 0: 2.022, nhãn 1: 4.397, nhãn 2: 3.484. SHA-256: `24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf` | Đây là toàn bộ dataset, không phải số mẫu test độc lập |
| Notebook ngoài repo | Chia stratified với test_size=0,2, random_state=42; CSV hiện tại sẽ tạo 1.981 mẫu test. Các ô đánh giá không có output đã lưu | Chưa có manifest/hash của split nối với lần train checkpoint; không khẳng định mẫu chưa từng dùng train/tuning |
| Notebook cũ trong repo | Báo cáo test đã lưu có 2.008 mẫu; tên lớp in positive/neutral/negative với support 408/896/704, macro-F1 đã làm tròn 0,97 | Không có SHA checkpoint/dataset. Thứ tự tên positive/negative in ngược mapping đã xác nhận. Không coi là kết quả model đang dùng |
| Checkpoint ngoài repo | `D:/Sentiment VietNam/phobert_finetuned.pth` có SHA `2d6a8fa589d4f44d982a622a297a88ae19b0def286433d1f2440962ff01e9bd3`, khác model triển khai; `D:/phobert_finetuned.pth` mới khớp SHA model hiện tại | Không thay model hoặc ghép báo cáo của model khác |

**N05 vẫn chưa kiểm được.** Cần tập held-out có nhãn thật hoặc manifest xác nhận ID/hash split, phiên bản CSV và tiền xử lý, gắn với checkpoint hiện tại; đồng thời xác nhận tập này không dùng train/tuning. Vì vậy `n_test_verified`, `macro_f1` và `confusion_matrix` vẫn null. Không lấy dự đoán PhoBERT làm đáp án và không suy ma trận nhầm lẫn từ các chỉ số đã làm tròn.

''' + s[end:]
start=s.index('## Số đo');end=s.index('## PhoBERT:',start)
s=s[:start]+'''## Số đo và dữ liệu thật của lượt này

| Luồng | Kết quả mới | Điều kiện |
|---|---|---|
| HPG qua FHSC thật | Giá: 11,681 giây; hoàn tất: 95,148 giây; 52 HTTP; ACK 202 sau 0,372 giây | Job `54cf03c01d3147c48c9109bf64b6b4d6`. Rời trang, F5 và hai tab dùng cùng job |
| PVD lịch sử phát lại | EPS 975,4242317 đồng/cp; P/E 16,608158; P/B 0,874445 | UI: 975 / 16,61 / 0,87. BCTC Q3/2026, giá 16.200 đồng ngày 20/11. YoY 25,01% / -70,5%; Năm giữ 15,17 / 0,94 / 1.868 |
| RSS thật, hai lượt | 6,993 / 5,302 giây; mỗi lượt 7 HTTP/7 feed, 300 bài | Nhập mới 4 rồi 0 bài; matched=3, analyzed=0 vì không có tiêu đề phù hợp mới cần phân loại |
| PhoBERT thật | 39,496 giây khi nạp đầu; 0,086 / 0,134 giây hai mẫu sau; rỗng trả 400 | Ba mẫu minh họa có ba nhãn, không phải phép đo F1 |
| Qwen bài báo thật | 17,234 giây; 0 FHSC, 2 Ollama HTTP, 1 generation | Câu hỏi mới để tránh cache; tóm tắt đọc từ cache được ghi riêng |
| Ollama tắt thật | Tám lượt local/cache không gọi FHSC/Ollama; hỏi tự do trả retryable | Lượt tự do ghi 1 HTTP lỗi và 1 attempt generation, không có suy luận hoàn tất |
| Thanh cuộn | 35 thao tác con đạt | 1440/1024/390 px, cửa sổ thấp, phím/kéo/vuốt/forced-colors; gom thành U01 |
| Unittest | 344/344 đạt trong 76,988 giây | Không dùng số 333 của lượt trước |

Không đổi rate limit 0,6 request/giây, phân trang hay cache. Không so hiệu suất trực tiếp 52 request lần này với 51 request trước vì điều kiện cache hồ sơ khác. QA 5012 chạy qua `run.ps1`, tắt RSS scheduler và giữ leader lock EOD để không lẫn request nền vào phép đo. Các ca giờ sàn, ngày nghỉ, xử lý bù và nguồn trễ dùng đồng hồ giả lập, SQLite riêng.

''' + s[end:]
# Improve the two core causal explanations without changing any source values.
s=s.replace('**M04:** Người dùng từng thấy “Theo dõi” vì Reports lấy `x.action=WATCH` mặc định trong kho thay cho trạng thái thật của payload;', '**M04:** Người dùng từng thấy “Theo dõi” vì Reports lấy `x.action=WATCH` mặc định trong kho thay cho trạng thái thật của payload;')
s=s.replace('**F04:** Người dùng từng thấy51và28trong cùng màn hình vì nhận xét đọc bộ điểm legacy còn dải điểm đọcScoringEnginev2;', '**F04:** Người dùng từng thấy 51 và 28 trong cùng màn hình vì nhận xét đọc bộ điểm legacy còn dải điểm đọc Scoring Engine v2;')
s=s.replace('hai nơi hiện51mà không sửa điểm hoặc lịch sử đã lưu.', 'hai nơi hiện 51 mà không sửa điểm hoặc lịch sử đã lưu.')
start=s.index('Ảnhtrướcthậttạitrạngthái');end=s.index('## Kết quả chạy lại',start)
s=s[:start]+'''Ảnh chụp thật khi chưa sửa được giữ trong `before/original-*.png` và `before/original-two-defects-before.json`. Cặp so sánh cuối phát lại asset JS đã lưu trước sửa trên **cùng SQLite/payload**, sau đó chụp bản sau; không chỉnh pixel. Cùng Microsoft Edge, zoom 100%, 1440 × 900: M04 cuộn 0 và F04 cuộn 381 ở cả hai tấm. Ô PhoBERT được mở ở cả hai bản để chiều cao nội dung không kẹp vị trí cuộn. [Manifest](manifest.json) kiểm tra viewport, scroll và dữ liệu nguồn giống nhau.

''' + s[end:]
# Keep the short final photo captions readable.
s=s.replace('Trước: dòngPVD01/12hiện“Theodõi”dùpayloadkhôngcóhànhđộngvàsignalsrỗng.', 'Trước: dòng PVD ngày 01/12 hiện “Theo dõi” dù payload không có hành động và signals rỗng.')
s=s.replace('Sau: cùngdòng/cùngJSONhiện“Khôngcótínhiệukíchhoạt”;PVD30/11cóWATCHtườngminhvẫn“Theodõi”.', 'Sau: cùng dòng/cùng JSON hiện “Không có tín hiệu kích hoạt”; PVD ngày 30/11 có WATCH tường minh vẫn hiện “Theo dõi”.')
s=s.replace('Trước: dảiCơbản51nhưngnhậnxét28/100,dùnghaibộđiểm.', 'Trước: dải Cơ bản 51 nhưng nhận xét 28/100, do đọc hai bộ điểm.')
s=s.replace('Sau: nhậnxétvàdảiđiểmcùng51,giữgiá/ngày/BCTC/tổngđiểm;haiảnhscroll381,1440×900.', 'Sau: nhận xét và dải điểm cùng 51; giữ giá, ngày, BCTC và tổng điểm. Hai ảnh có cùng scroll 381 và viewport 1440 × 900.')
p.write_text(s,encoding='utf-8')
def link(m):
 t=m.group(2)
 if t=='../report-before-20261203.md':t='report-before-20261203.md'
 elif not t.startswith(('http:','https:','#','/')):t=OUT.name+'/'+t
 return '['+m.group(1)+']('+t+')'
(OUT.parent/'report.md').write_text(re.sub(r'\[([^\]]*)\]\(([^)]+)\)',link,s),encoding='utf-8');print('Report prose refined')
