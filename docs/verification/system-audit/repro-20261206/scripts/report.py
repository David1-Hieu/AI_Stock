import json,ast,re,html,unicodedata,hashlib,subprocess
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0,str(Path.cwd()))
from ai.sentiment.preprocessing import clean_text
ROOT=Path.cwd();OUT=ROOT/'docs/verification/system-audit/repro-20261206'
nb=json.loads(Path('D:/Sentiment VietNam/outputs_text_eda/text_preprocessing_eda.ipynb').read_text(encoding='utf-8'));tree=ast.parse(''.join(nb['cells'][8]['source']));nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='clean_text' or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id.endswith('_PATTERN') for t in n.targets)];ns={'pd':pd,'re':re,'html':html,'unicodedata':unicodedata};exec(compile(ast.Module(body=nodes,type_ignores=[]),'<eda-cell8-function-only>','exec'),ns)
raw=pd.read_csv('D:/Sentiment VietNam/raw_dataset.csv',encoding='utf-8-sig',dtype=str,sep=None,engine='python',keep_default_na=False);different=sum(ns['clean_text'](s)!=clean_text(s) for s in raw['title']);assert different==0
(OUT/'api/eda-functional-parity.json').write_text(json.dumps({'rows':len(raw),'different_cleaned_strings':different,'scope':'Executed only cleaning function and regex constants extracted from EDA cell8; not a reconstruction of checkpoint training run.'},indent=2),encoding='utf-8')
flows=json.loads((OUT/'api/flows.json').read_text(encoding='utf-8'));records={r['case']:r for r in flows['records']};parity=json.loads((OUT/'api/token-parity.json').read_text(encoding='utf-8'));env=json.loads((OUT/'api/environment.json').read_text());trace=json.loads((OUT/'api/runtime-trace.json').read_text(encoding='utf-8'));loaded=next(x for x in trace if x['kind']=='loaded');load=next(x for x in trace if x['kind']=='torch.load');long=next(x for x in trace if x['kind']=='tokenizer_call' and x['untruncated_lengths'][0]>256);assert load['weights_only'] is True
h=hashlib.sha256()
with Path(load['path']).open('rb') as f:
 for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
assert h.hexdigest()=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9'
old=json.loads((ROOT/'docs/verification/system-audit/fixes-20261203/manifest.json').read_text(encoding='utf-8'));assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest for p,digest in old['changed_files_sha256'].items());images={}
for name in ['M04-before.png','M04-after.png','F04-before.png','F04-after.png']:
 p=ROOT/'docs/verification/system-audit/fixes-20261203/images'/name;images[name]=hashlib.sha256(p.read_bytes()).hexdigest();assert any(i['file']==name and i['sha256']==images[name] for i in old['images'])
manifest={'HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'dirty':True,'application_changes_this_turn':['requirements.txt','README.md'],'display_fix_files_unchanged':True,'pairs_sha256':images,'requirements_before':env['requirements_sha256'],'requirements_after':env['requirements_after_sha256'],'clean_python':env['python'],'checkpoint_sha256':h.hexdigest(),'independent_quality':'chưa kiểm chứng','fresh_tests':{'targeted_unittest_pass':22,'manual_titles':3,'rss_replay_classified':3,'live_screener_symbols':['HPG'],'live_analysis_job_state':records['analysis-final-live']['response']['job']['state']},'full_39_or_344_rerun':False}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'git-status.txt').write_text(subprocess.check_output(['git','status','--porcelain=v1'],text=True,encoding='utf-8'),encoding='utf-8');(OUT/'source-diff.txt').write_text(subprocess.check_output(['git','diff','--','requirements.txt','README.md'],text=True,encoding='utf-8'),encoding='utf-8')
text=f'''# Tái lập pipeline PhoBERT và cài sạch — 06/12/2026

## Hai kết luận chính

1. **Chưa xác minh tiền xử lý lúc train checkpoint.** Tái tạo được file dữ liệu hiện tại từ logic EDA, nhưng không có manifest/hash hoặc nhật ký xác nhận lần train tạo checkpoint1b867443…f9da9 đã đọc đúng file đó. Giữ `clean_text_v1`, Underthesea tắt; không chọn cấu hình từ vẻ hợp lý của dự đoán.
2. **Cài sạch và bốn luồng thử đã đạt sau sửa requirements.txt.** Cài nguyên bản thất bại do không khai báo kho Vnstock v6. Đã thêm kho chính thức, giữ nguyên các phiên bản ghim, cài thành công trongvenv mới Python3.12.10, `pip check`đạt; Flask chạy qua`run.ps1 -Python <venv mới>`không dùng nhầm môi trường cũ.

HEAD`{manifest['HEAD']}`, còn thay đổi chưa commit; không tạo commit. Lượt này chỉ sửa requirements.txt và README.md, không sửa predictor/tiền xử lý. [Manifest](manifest.json), [git status](git-status.txt), [diff hai file](source-diff.txt). Năm file sửa M04/F04 và bốn ảnh giữ nguyên hash. Bằng chứng [M04 trước](../fixes-20261203/images/M04-before.png)/[sau](../fixes-20261203/images/M04-after.png), PVD01/12/2026, mong đợi Không có tín hiệu kích hoạt; [F04 trước](../fixes-20261203/images/F04-before.png)/[sau](../fixes-20261203/images/F04-after.png), PVD20/11/BCTCQ3/2026, mong đợi nhận xét và dải điểm cùng51.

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
'''
for item in parity:
 a=item['flask']['manual'];b=item['flask']['rss'];text+=f"| {item['title']} | {len(a['input_ids'])} | {len(b['input_ids'])} | Chuỗi trước tokenizer giống nhau; token nội dung/mask nội dung khớp; vector đầy đủ {'khớp' if item['full_vectors_equal'] else 'khác chỉ phần padding'} |\n"
text+=f'''
[Toàn bộ chuỗi, tokenIDs và attention mask](api/token-parity.json), [trace thật trong Flask](api/runtime-trace.json). HPG có24token nội dung ở cả hai đường; RSSbatchghép cùngACB29token nên thêm5PAD(id1) và5số0trongmask. Không được gọi hai vector đầy đủ bằng nhau; sau bỏpadding thìIDs/masknội dung khớp3/3. ACB29vàPVD24token có vector đầy đủ khớp. Không clean lại sau segmentation; runtime hiện bỏ qua segmentation vì tắt.

Phía train của phép đối chiếu đểnull/chưa xác minh, không giả định notebook nguồn là lần train cuối. Muốn so đếnIDs/maskvớitrain cần inputraw và text thật đi vào tokenizer của lầntrain, tokenizerassets/revision, preprocessingconfig vàmanifest củacheckpoint.

## Môi trường cài sạch và khởi động

Python không được pin patch trongrepo. READMEhiện hành nêu3.12+; pandas-ta0.4.71b0cóRequires-Python>=3.12, vì vậy hướng dẫn bootstrap chung>=3.10 không đủ. Đã dùngPython**3.12.10 Windowsx64**, tạo venv mới **khôngsystem-site-packages**, đường dẫn`{env['venv']}`.

Cài trước sửa: `python -m pip install -r requirements.txt`báo không tìm thấyvnstock6.0.1. [Log nguyên bản](logs/pip-install-original.log). [Tài liệu chính thức](https://vnstocks.com/docs/vnstock/v6/cai-dat) nêu hệ sinh thái6 dùng kho`https://vnstocks.com/api/packages`. Đã thêm`--extra-index-url`này và commentPython>=3.12; không hạ/đổi versionpins để vượt lỗi.

Cài lại bằngrequirements.txtđãsửa:exit0, [log](logs/pip-install-fixed.log), [pipcheck](logs/pip-check.log)không xung đột. [Phiên bản thực cài](logs/clean-versions.json):vnstock6.0.1/oapi0.1.2/quant1.0.0,pandas-ta0.4.71b0,torch2.15.0,transformers4.57.6,underthesea8.3.0,Flask3.0.3. [Freeze đầy đủ](logs/pip-freeze.txt), [snapshot dependency đãresolve](requirements-resolved.txt). Những gói còn ràng buộc khoảng có thể đổi theo thời gian; snapshot này chỉ chứng minhWindows/Python đã ghi, không bảo đảm mọiOS/Python tương lai.

Flask QA PID{flows['runtime']['pid']}, runtimePython`{flows['runtime']['python']}`. `run.ps1 -Python <đườngdẫntrên> -Port5012`; SQLite`qa.sqlite`riêng, chỉ thêm3vị thế thử. [Thông tin môi trường](api/environment.json), [lệnh/flow](scripts/clean_flows.py), [logFlask](logs/flask.err.log). QAđãdừngsaukiểmtra.

Checkpoint được nạp thực sự:`{load['path']}`;SHA-256`{h.hexdigest()}`tínhđộclập khớppredictor. AutoConfig/AutoTokenizer local_files_only=True, config.id2labelkhớp0negative/1neutral/2positive. Underthesea8.3càiđượcnhưng**khôngđượcgọi**trongchuỗi này. `model.training=False`,weights_only=True,strict=Truetheomã;giới hạnthật{long['untruncated_lengths'][0]}→{long['actual_nonpadding_lengths'][0]}token. Phiênbảnpipeline`{loaded['status']['model_version']}`.

Observer chỉ làhookQAghiinputs/outputs,khôngsửamãpredictor,modelhaycôngthức. Hookgiữsignaturetorch.loadđểkhôngđổinhánhweights_only. Không dùngsite-packagescủamôi trườngchungđểchạyFlask; controllerchỉgửiHTTP, PythoncủaFlaskđãxácnhậntừruntime.

## Các ca thực sự chạy ở lượt này

| Ca | Nguồn | Kết quả |
|---|---|---|
'''
for record in flows['records']:
 r=record['response'];detail=''
 if record['case']=='rss-refresh':detail=f"analyzed={r['analyzed']}, matched={r['matched']}"
 elif record['case']=='screener-live':detail=f"success={r['success']}, data_status={r['data_status']}, rows={r['count']}, errors={r['errors']}"
 elif record['case']=='analysis-final-live':detail=f"job={r['job']['id']}, state={r['job']['state']}, errors={r['job']['errors']}"
 elif record['case'].startswith('manual'):detail=r.get('label_vi','')+' (chỉ smoke, không gold)'
 text+=f"| {record['case']} | {'FHSC thật' if 'live' in record['case'] else 'Flask/predictor thật; RSS fixture khi có'} | HTTP{record['http_status']}, {record['seconds']}s; {detail} |\n"
text+='''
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
'''
(OUT/'report.md').write_text(text,encoding='utf-8');main=ROOT/'docs/verification/system-audit/report.md';s=main.read_text(encoding='utf-8');s+='\n\n## Kiểm tra tái lập và môi trường sạch — 06/12/2026\n\n[Báo cáo mới](repro-20261206/report.md): chưa xác minh preprocessing lúc train; manual/RSS khớp token nội dung3/3, khác padding ở1mẫu. Cài sạch nguyên bản thất bại vì thiếu kho Vnstock; đã bổ sung extra-index chính thức, cài lại vàpipcheckđạt. Flaskvenvmới chạy22testmục tiêuđạt vàgọiBộlọc/PhântíchHPGquaFHSCthật thànhcông. Khôngcoiđâylàchạylạitoànbộ39ca/344test. GiữhashM04/F04; filecacheBộlọcgầnnhấtđượccậpnhậtkhichạythử,đượcghirõtrongbáocáo.\n';main.write_text(s,encoding='utf-8')
print('Report saved; clean install + parity + source smoke verified')

