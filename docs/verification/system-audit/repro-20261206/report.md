# Tái lập pipeline PhoBERT và cài sạch — 06/12/2026

## Hai kết luận chính

1. **Chưa xác minh tiền xử lý lúc train checkpoint.** Tái tạo được file dữ liệu hiện tại từ logic EDA, nhưng không có manifest/hash hoặc nhật ký xác nhận lần train tạo checkpoint1b867443…f9da9 đã đọc đúng file đó. Giữ `clean_text_v1`, Underthesea tắt; không chọn cấu hình từ vẻ hợp lý của dự đoán.
2. **Cài sạch và bốn luồng thử đã đạt sau sửa requirements.txt.** Cài nguyên bản thất bại do không khai báo kho Vnstock v6. Đã thêm kho chính thức, giữ nguyên các phiên bản ghim, cài thành công trongvenv mới Python3.12.10, `pip check`đạt; Flask chạy qua`run.ps1 -Python <venv mới>`không dùng nhầm môi trường cũ.

HEAD`cd0f683ce7074e1d4b2401729d39cb8a8996c772`, còn thay đổi chưa commit; không tạo commit. Lượt này chỉ sửa requirements.txt và README.md, không sửa predictor/tiền xử lý. [Manifest](manifest.json), [git status](git-status.txt), [diff hai file](source-diff.txt). Năm file sửa M04/F04 và bốn ảnh giữ nguyên hash. Bằng chứng [M04 trước](../fixes-20261203/images/M04-before.png)/[sau](../fixes-20261203/images/M04-after.png), PVD01/12/2026, mong đợi Không có tín hiệu kích hoạt; [F04 trước](../fixes-20261203/images/F04-before.png)/[sau](../fixes-20261203/images/F04-after.png), PVD20/11/BCTCQ3/2026, mong đợi nhận xét và dải điểm cùng51.

Kết quả38/39ca và344unittest là bằng chứng lượt trước, không chạy lại toàn bộ trong lượt này. **Lượt này chạy mới22test mục tiêu đạt**, ba tiêu đề nhập tay, ba bài RSS phát lại, một lượt BộlọcHPG và một jobPhântíchHPG bằngFHSCthật. Không gọi ba tiêu đề là tập đánh giá chất lượng.

## Truy vết dữ liệu train

[Notebook và ô mã](api/training-lineage.json), [chuỗi dữ liệu hiện tại](api/dataset-chain-check.json), [hàm clean thực thi riêng từ EDA](api/eda-functional-parity.json).

| Bằng chứng | Nội dung | Điều có thể / không thể kết luận |
|---|---|---|
| Notebook cũ trongrepo | Đọc `final_dataset.csv`, cột `title`; AutoTokenizer vinai/phobert-base, truncation/padding=True,max_length256. Có output cũ nhưng execution_count không còn | Import nltk.word_tokenize không chứng minh có gọi tách từ. Dataset hiện tại lại có cộttext, không phải chính định dạnginputđãđọc ởoutputcũ |
| Notebook ngoài repo | Đọc`D:/Sentiment VietNam/final_dataset.csv`(hoặc/contenttrênColab), cộttext; tokenizer vinai/phobert-base,max_length256,padding=False rồi DataCollatorWithPadding; mapping0negative/1neutral/2positive | Các ô hiện tại không có output thực thi, không gắn SHA checkpoint. Đây là mã có thể chạy, chưa xác nhận là mã đã tạo weights đang dùng |
| EDA ngoài repo | Đọc raw_dataset.csv, đổi title→text; clean ởcell8; bỏ trống, loại text có nhãn mâu thuẫn, gộp trùng(cleaned text,label), giữ thứ tự; xuấttext/labelvàUTF8BOMởcell24 | Đã thực thi riêng hàmclean trongcell8vàđối chiếu với backend trên10.036dòng:0chuỗi khác. Chạy lại quy tắc lọc giữ9.903dòng, **đúng từng cặp text/label và thứ tự** với final_dataset.csv hiện tại |
| Trạng thái tách từ | Không thấy lời gọi Underthesea trong chuỗi xuất hiện tại; cleaner thay gạch dưới đầu vào thành khoảng trắng | Chứng minh logic xử lý của file hiện có, không chứng minh checkpoint đã được train từ đúng bytes này. Không dựa vào import hoặc vài dấu gạch dưới |

raw_dataset.csv:10.036dòng(title,url,label),SHA70379193201532b379c7c4a5421cf0d8514d7292cb10b987e5d61eb074f11b0c. final_dataset.csv:9.903dòng(text,label),SHA24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf; làm sạch lại0dòng thay đổi. Không ghi đè CSV và không chia lại train/test.

Chưa có liên hệ mật mã giữa export dữ liệu, notebook đã thực thi và checkpointđích. Vì vậy không công bố “train dùng clean-only” hoặc “train dùng Underthesea” như sự thật đã xác nhận. Metadata/runtime mapping hiện tại đúng0/1/2, nhưng outputclassification_report cũ in đảo tênpositive/negative và không gắn weights mới; không dùng nó để xác nhận lần train cuối.

## So sánh hai đường Flask

Ba đầu vào thử bên dưới không có nhãn chuẩn độc lập. RSS làXMLkiểm thử phục vụ quaHTTPcục bộ, được **provider/parser RSS thật** đọc, lọc theo ba vị thếQA và chạy **checkpointthật**, không mock mô hình. Không gọi đây là tin thật từCafeF.

| Tiêu đề | Token nhập tay | TokenRSS (cópadding) | Kết quả |
|---|---:|---:|---|
| Tập đoàn Hòa Phát (HPG) báo lãi 2.500 tỷ đồng, tăng 15% trong quý III. | 24 | 29 | Chuỗi trước tokenizer giống nhau; token nội dung/mask nội dung khớp; vector đầy đủ khác chỉ phần padding |
| Ngân hàng Á Châu (ACB) ghi nhận thu nhập lãi thuần 7.200 tỷ đồng, chi phí hoạt động giảm 3%. | 29 | 29 | Chuỗi trước tokenizer giống nhau; token nội dung/mask nội dung khớp; vector đầy đủ khớp |
| PV Drilling (PVD) dự kiến doanh thu 1.800 tỷ đồng từ dịch vụ khoan dầu khí. | 24 | 24 | Chuỗi trước tokenizer giống nhau; token nội dung/mask nội dung khớp; vector đầy đủ khớp |

[Toàn bộ chuỗi, tokenIDs và attention mask](api/token-parity.json), [trace thật trong Flask](api/runtime-trace.json). HPG có24token nội dung ở cả hai đường; RSSbatchghép cùngACB29token nên thêm5PAD(id1) và5số0trongmask. Không được gọi hai vector đầy đủ bằng nhau; sau bỏpadding thìIDs/masknội dung khớp3/3. ACB29vàPVD24token có vector đầy đủ khớp. Không clean lại sau segmentation; runtime hiện bỏ qua segmentation vì tắt.

Phía train của phép đối chiếu đểnull/chưa xác minh, không giả định notebook nguồn là lần train cuối. Muốn so đếnIDs/maskvớitrain cần inputraw và text thật đi vào tokenizer của lầntrain, tokenizerassets/revision, preprocessingconfig vàmanifest củacheckpoint.

## Môi trường cài sạch và khởi động

Python không được pin patch trongrepo. READMEhiện hành nêu3.12+; pandas-ta0.4.71b0cóRequires-Python>=3.12, vì vậy hướng dẫn bootstrap chung>=3.10 không đủ. Đã dùngPython**3.12.10 Windowsx64**, tạo venv mới **khôngsystem-site-packages**, đường dẫn`C:\Users\ASUS-PRO\AppData\Local\Temp\ai-stock-clean-20261206-f8de87d5`.

Cài trước sửa: `python -m pip install -r requirements.txt`báo không tìm thấyvnstock6.0.1. [Log nguyên bản](logs/pip-install-original.log). [Tài liệu chính thức](https://vnstocks.com/docs/vnstock/v6/cai-dat) nêu hệ sinh thái6 dùng kho`https://vnstocks.com/api/packages`. Đã thêm`--extra-index-url`này và commentPython>=3.12; không hạ/đổi versionpins để vượt lỗi.

Cài lại bằngrequirements.txtđãsửa:exit0, [log](logs/pip-install-fixed.log), [pipcheck](logs/pip-check.log)không xung đột. [Phiên bản thực cài](logs/clean-versions.json):vnstock6.0.1/oapi0.1.2/quant1.0.0,pandas-ta0.4.71b0,torch2.15.0,transformers4.57.6,underthesea8.3.0,Flask3.0.3. [Freeze đầy đủ](logs/pip-freeze.txt), [snapshot dependency đãresolve](requirements-resolved.txt). Những gói còn ràng buộc khoảng có thể đổi theo thời gian; snapshot này chỉ chứng minhWindows/Python đã ghi, không bảo đảm mọiOS/Python tương lai.

Flask QA PID5436, runtimePython`C:\Users\ASUS-PRO\AppData\Local\Temp\ai-stock-clean-20261206-f8de87d5\Scripts\python.exe`. `run.ps1 -Python <đườngdẫntrên> -Port5012`; SQLite`qa.sqlite`riêng, chỉ thêm3vị thế thử. [Thông tin môi trường](api/environment.json), [lệnh/flow](scripts/clean_flows.py), [logFlask](logs/flask.err.log). QAđãdừngsaukiểmtra.

Checkpoint được nạp thực sự:`D:\Graduate project\Graduate project\ai\sentiment\models\phobert_finetuned\phobert_finetuned.pth`;SHA-256`1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`tínhđộclập khớppredictor. AutoConfig/AutoTokenizer local_files_only=True, config.id2labelkhớp0negative/1neutral/2positive. Underthesea8.3càiđượcnhưng**khôngđượcgọi**trongchuỗi này. `model.training=False`,weights_only=True,strict=Truetheomã;giới hạnthật722→256token. Phiênbảnpipeline`c262071112214de779b1223c4f5d1131097e9e6ca999a2207a8cf96f744cb391`.

Observer chỉ làhookQAghiinputs/outputs,khôngsửamãpredictor,modelhaycôngthức. Hookgiữsignaturetorch.loadđểkhôngđổinhánhweights_only. Không dùngsite-packagescủamôi trườngchungđểchạyFlask; controllerchỉgửiHTTP, PythoncủaFlaskđãxácnhậntừruntime.

## Các ca thực sự chạy ở lượt này

| Ca | Nguồn | Kết quả |
|---|---|---|
| status | Flask/predictor thật; RSS fixture khi có | HTTP200, 45.741s;  |
| manual-0 | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.19s; Tích cực (chỉ smoke, không gold) |
| manual-1 | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.149s; Trung tính (chỉ smoke, không gold) |
| manual-2 | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.13s; Trung tính (chỉ smoke, không gold) |
| rss-refresh | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.978s; analyzed=3, matched=3 |
| rss-feed | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.062s;  |
| max-length | Flask/predictor thật; RSS fixture khi có | HTTP200, 0.554s;  |
| screener-live | FHSC thật | HTTP200, 24.432s; success=True, data_status=complete, rows=1, errors=[] |
| analysis-submit-live | FHSC thật | HTTP202, 0.048s;  |
| analysis-final-live | FHSC thật | HTTP200, 101.801s; job=a652331dd8c8427586d4ec9191da57e9, state=complete, errors={} |

[Payload HTTP đầy đủ](api/flows.json). GọiBộlọcHPGtrước,rồimớigửiPhântíchHPG;khôngchồnglượtFHSC. Bộlọcra1dòng,cơbản/giáhợplệ;Phântíchhoàntấtkhônglỗinguồn.Khôngmởtrìnhduyệttronglượtnày,khônggọitoànbộ39caweblàđãchạylại.

**Lưu ý lưu trữ:**SQLitecánhânkhôngđượcchọnchoQA; tuy nhiênBộlọchiệnghifilecache`batch_results/web_screener_latest.json`ngoàiSQLite. Lượtgọithậtđãcậpnhậtfile“kếtquảgầnnhất”nàybằngHPG;khôngkhẳngđịnhfilecacheđóđượcgiữnguyên. Ảnh/bảnnghiM04/F04đượcbămvàgiữnguyên. CầncôlậpcảđườngdẫncachefilekhiphépQAđòihỏikhôngcậpnhậtkếtquảgầnnhấtdùngchung.

22unittestmục tiêu chạy **bằngPythonvenvmới** đềuđạt: tiềnxửlýPhoBERT,API nhập tay,isolationstockflowvàchẩnđoánnguồn. [Log](logs/targeted-tests.log). Không cài thêm gói thủ công ngoài requirements để làm chúng đạt.

## Đánh giá chất lượng vẫn chưa kiểm chứng

Không có tập held-out cónhãnthật và manifest nối đúngcheckpointđích; không chia lại9.903dòng để giả địnhđộc lập, không dùng nhãn dự đoán làm gold. Không tínhmacro-F1/precision/recall/F1hayconfusionmatrixmới và không dùng3tiêuđềđểchọnUnderthesea. Cầnbổsungtừlầntraincuối:

- Dataset đầu vào chính xác vàmanifesthash từraw→clean→segmentation(nếu có)→filetrain, notebook/scriptđãchạyvàoutput/exportloggắnSHAcheckpoint1b867443…f9da9.
- Tokenizerassets/revision, mappingnhãn,max_length,padding/collator, hàmclean,Undertheseabật/tắt/phiênbản vàmẫuchuỗingaytrướctokenizerđãghiởtrain.
- heldout_test.csv/jsonl cóID/raw_text/nhãnngườigán; train/validation/testIDs hoặc hashtext vàmanifest chứng minhtestkhôngdùngtrain/tuning. Cầnnộidungtrain/valhoặchashchuẩnhóaphùhợpđểkiểmtratrùng/near-duplicate.
- Nếuđốichiếukếtquảcũ: predictions_test.csv(y_true,y_pred/logits,ID),metricsvàma trậnnhãnđúngthứtự,gắncheckpoint/dataset/splithash.

[Bằngchứngđánhgiácũ](../sealed-20261206/report.md). CaN05giữ“chưa kiểm chứng”.
