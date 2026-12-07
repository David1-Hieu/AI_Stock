import json,re,collections,shutil
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];OLD=OUT.parent
load=lambda n:json.loads((OUT/n).read_text(encoding='utf-8'))
old=json.loads((OUT/'before/case-ledger.json').read_text(encoding='utf-8'))['cases'];cases={c['id']:dict(c) for c in old}
for c in load('api/flow-cases.json')+load('api/ui-mutations.json')['cases']:cases[c['id']].update(c)
proof={'D01':'api/ui-screens-chat.json','D02':'api/final-ui-checks.json','A01':'api/hpg-live.json','F01':'api/pvd-replay-trace.json','F02':'api/hpg-live-job.json','F03':'api/acb-saved.json','F04':'api/two-defects-after.json','N01':'api/rss-live-2.json','N04':'api/phobert-real.json','N05':'api/phobert-evaluation-audit.json','C01':'api/ui-screens-chat.json','C02':'api/offline-chat.json','C04':'api/chat-article-real.json','C05':'api/offline-chat.json','C06':'api/final-ui-checks.json','C07':'api/final-ui-checks.json','C08':'api/final-ui-checks.json','U01':'api/scrollbars-final.json','U02':'api/ui-screens-chat.json'}
for id,path in proof.items():assert (OUT/path).exists(),path;cases[id]['proof']=path;cases[id]['status']='Chưa kiểm được' if id=='N05' else 'Đạt'
h=load('api/hpg-live.json');cases['A01']['observed']=f"Job{h['job_id']}: HTTP202, giá{h['price_seconds']}s, complete{h['total_seconds']}s/{h['fhsc_http_observed']}HTTP FHSC; rời trang/F5/hai tab cùngID"
cases['M04'].update(observed='PVD01/12 hiện Không có tín hiệu kích hoạt; PVD30/11 có WATCH tường minh vẫn hiện Theo dõi; rawSQL/JSON trước-sau giống nhau',proof='api/two-defects-after.json',status='Đạt')
cases['F04']['observed']='Dải điểm và nhận xét cùng51/100 từscoring.components.fundamental; nguồnlegacy28 vẫn được giữ nguyên, F5/jobcùngphiên/0/null đã thử riêng'
cases['F02']['observed']='HPG gọi thật mới: giá20.100đ03/12, EPSước tính3250,80668, PE6,18/PB1,14; điểm cơ bản77; đầu vào cổ phiếu bổ sung đã đối chiếu'
cases['F03']['observed']='Đọc lại stateACB trênFlask: ROE17,5577%năm2025, điểm65; các chỉ tiêu chưa đủ đầu vào vẫnnull và cólýdo; UIđã mở lại'
n=load('api/rss-live-2.json');cases['N01']['observed']=f"Hai lượt thật7feed/7HTTP,300bài/lượt; lượt1mới4,lượt2mới{n['response']['catalog_new']}; matched3/analyzed0; không có bài mới phù hợp cần phân loại"
cases['N05']['observed']='Repo không cótest độc lập; ngoài repo cóCSV9903mẫu(0:2022/1:4397/2:3484), nhưng không cómanifest split/hash nối checkpoint; reportcũ2008mẫu không đủ xác minh; không báoF1hiện tại'
cases['C04']['observed']='Hỏi bài100tỷ bằng Qwen thật:17,234s,0FHSC/2OllamaHTTP/1generation; phản hồi giữ đúngbài khi đổi bài, summary đọc cache được tách riêng'
cases['C05']['observed']='Ollama dừng thật: tự do báo retryable;0FHSC/1HTTPmôhình lỗi; counter ghi1lượt thử generation, không phải suy luận hoàn tất; nội dung vẫn còn'
for c in cases.values():c['rerun']='Đã rà lại, chưa đủ điều kiện đánh giá' if c['id']=='N05' else 'Đã chạy lại trên bản sau sửa';assert (OUT/c['proof']).exists(),c
counts=collections.Counter(c['status'] for c in cases.values());assert counts=={'Đạt':38,'Chưa kiểm được':1}
(OUT/'api/case-ledger.json').write_text(json.dumps({'counts':dict(counts),'not_rerun':0,'cases':list(cases.values())},ensure_ascii=False,indent=2),encoding='utf-8')
manifest=load('manifest.json');short=manifest['display_fix_fingerprint'][:16]
report=f'''# AI Stock — xử lý hai lỗi điểm/tín hiệu và kiểm thử lại

Lượt tiếp nối ngày03–04/12/2026, HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772` cùng chỉnh sửa local. Bản sửa có dấu vân tay `{short}`; [manifest](manifest.json) ghi SHA-256 của4file liên quan và runtime thực tế.

**Kết quả mới:38/39ca người dùng đạt,0lỗi,1chưa kiểm được.** Đã thao tác lại39ca; caN05 đã rà lại bằng chứng nhưng chưa đủ điều kiện đánh giá model, không được tính đạt. Không kế thừa ca đạt cũ: cột “Chạy lại” và tệp mới ở bảng dưới chứng minh từng ca. **344/344unittest đạt trong76,988s**, gồm11ca hồi quy mới, tách khỏi39ca người dùng. [Log](logs/unittest-full.log), [11ca mục tiêu](logs/display-regression.log), [ledger](api/case-ledger.json).

[Báo cáo trước36/39](../report-before-20261203.md) và API/ảnh trước vẫn được giữ riêng; không lấy số cũ để báo đạt trên bản mới. SQLiteQA được backup từDBQA của lượt trước, tách khỏi`data/stock_analyze.db`; các trường hợp lỗi/scheduler/CRUD dùngDBQA riêng. 7mã theo dõi và1vị thế trongDBchính trước-sau giống nguyên các hàng.

## Hai ca lỗi đã xác định và tái hiện

| ID | Màn hình/mã/phiên | Mong đợi | Trước sửa | Sau sửa |
|---|---|---|---|---|
| M04 | Báo cáo & tín hiệu,PVD,01/12/2026 | Đã chạy và không kích hoạt phải nói rõ, không là hành độngWATCH | “Theo dõi” | “Không có tín hiệu kích hoạt” |
| F04 | Phân tíchPVD/tabTổng quan,giá20/11/2026,BCTCQ3/2026,job`audit-pvd-20261120` | Nhận xét và dải điểm cùng loại điểm, cùng bản phân tích | DảiCơ bản51,0; nhận xét28/100 | DảiCơ bản51,0; nhận xét“Điểm cơ bản51/100” |

**M04:** Người dùng từng thấy “Theo dõi” vì Reports lấy `x.action=WATCH` mặc định trong kho thay cho trạng thái thật của payload; [ảnh sau](images/M04-after.png) và [JSON/SQL không đổi](api/two-defects-after.json) xác nhận nhãn đã được sửa bằng đúng payload.

**F04:** Người dùng từng thấy51và28trong cùng màn hình vì nhận xét đọc bộ điểm legacy còn dải điểm đọcScoringEnginev2; [ảnh sau](images/F04-after.png) cùng [JSON](api/two-defects-after.json) xác nhận hai nơi hiện51mà không sửa điểm hoặc lịch sử đã lưu.

### M04: truy từ nguồn đến UI

| Chặng | Field/giá trị thực tế | Kết luận |
|---|---|---|
| Kết quả quy tắc được ghi trênQA | `payload.success=true`, `payload.signals=[]`, không`system_action` | Không có hành động nào trong payload |
| SQLite | PVD,`analysis_date=2026-12-01`,`created_at=2026-12-03T21:25:46+07:00`,`window_sessions=5`; cột`action=WATCH` | `database.save_recommendation`mặc địnhWATCH khi không có hành động; không đủ chứng cứ rằng quy tắc trảWATCH |
| Flask | `GET /api/recommendations/latest`giữ`x.action=WATCH`vàpayloadrỗngtínhiệu | APIkhông đổi nghĩa/không mất payload |
| UItrước | `static/js/reports_page.js`đọc`p.system_action||x.action` | **Điểm lệch đầu tiên khi diễn giải:** fallback cột mặc định thành tín hiệu |
| UIsau | `StockApp.signalInfo(x)`đọc trạng thái hoàn tất/hành độngtườngminh/`signals=[]` | `no_trigger`,hiện“Không có tín hiệu kích hoạt” |

Đối chứng cùng bảng: PVDphiên30/11có`payload.system_action=WATCH`,tạo01/12lúc03:01, vẫn hiện“Theo dõi” đúng. Ngày nguồn dùng`analysis_date`, không dùng ngày tạo sau nửa đêm. Bảngrecommendations là bản hiện hành theo khóa(mã,ngày,window); các lầnghiđè đượcarchive`analysis_revisions`ởluồngsẵn có. Bản sửa không đổi truy vấn chọn bản ghi, khôngxóa/ghi lại lịch sử; hàm trình bày chỉ dùng payload của chính dòng được chọn.

`signalInfo`phân biệt:complete+cóhànhđộng→hànhđộng;success+khônghànhđộng+signalsrỗng→no_trigger;not_run/analysis_required→chưa chạy;incomplete→chưa đủ;error/failed→gặp lỗi. Dữ liệu legacy thiếu trạng thái hoàn tất hiện“Chưa xác minh trạng thái tín hiệu”, không khẳng địnhđãchạy hoặc khôngkíchhoạt. Hàm được dùng chung ở Reports và vùng tín hiệu Tổngquan/Theodõi5phiên.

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

Đã thử thêm ba jobQAcùngmã/cùngphiên với điểm88,0,null và mởđíchdanhjobgốc51; F5vẫn đúngID/điểm, không lấylượt mới hơn theo cùng ngày đểghiđè bảnđangxem. [Bằng chứng](api/zero-missing-job-selection.json). Bản gốc `result_json` không đổi; các bản thử được xóa khỏiQA sau phép thử.

### File sửa và kiểm thử hồi quy

- `static/js/common.js`:haihàm trình bày thuần`signalInfo`(dòng28),`fundamentalAssessment`(dòng41).
- `static/js/reports_page.js`:dòng5–6dùngtrạngtháitừpayload,khôngfallbackWATCHtừkho.
- `static/js/analysis_page.js`:dòng437/450chọnnhậnxétcùngcomponent;dòng495giữ0/null;vùngtínhiệudùnghàmchung.
- `tests/test_display_result_consistency.py`:11testmục tiêu cho hai lỗi,0/null,bộđiểmcũ,bankpartial,vàcáctrạngtháiquytắc.

Ảnhtrướcthậttạitrạngtháichưasửađượclưutrong`before/original-*.png`/`before/original-two-defects-before.json`. CặpsosánhcuốidùngassetJSđãlưutrướcsửa để phát lại bảntrước trên**cùngSQLite/payload**rồichụpbảnsau; khôngchỉnhpixel. MicrosoftEdge,zoom100%,1440×900; M04scroll0vàF04scroll381ởcảhaitấm. MởôPhoBERTởcảhaibảnđểtránhchiềucaonộidungkhácnhaugâykẹpvịtrícuộn. [Manifest](manifest.json)assertviewport/scrollvàrawsourcegiốngnhau.

## Kết quả chạy lại39ca người dùng

Mỗi hàng là ca cũ đã được chạy lại trên nguồn mới; cảnh lỗi/nguồn được mô phỏng vẫn ghi rõ, không được gọi là kiểm chứnglive. Không có ca nào chỉ kế thừa kết quả cũ.

| ID | Thao tác/kỳ vọng | Kết quả quan sát mới | Trạng thái | Chạy lại / nguồn / tệp |
|---|---|---|---|---|
'''
for c in cases.values():report+='| '+' | '.join([c['id'],c['operation']+' → '+c['expected'],c['observed'],c['status'],c['rerun']+' · '+c['kind']+' · [Tệp]('+c['proof']+')'])+' |\n'
report+='''
## Số đo và dữ liệu thật của lượt này

| Luồng | Số đo mới | Ghi chú |
|---|---|---|
| HPG/FHSCthật | Giá11,681s;hoàntất95,148s;52HTTP;ACK202sau0,372s | Job54cf03c01d3147c48c9109bf64b6b4d6;rờitrang/F5/haitabcùngjob;khôngtăngBCTCkhichỉđọctiếnđộ |
| PVDlịchsử/phátlại | EPS975,4242317đ/cp;PE16,608158;PB0,874445 | UI975/16,61/0,87;QuýQ3/2026/giá16.200đ20/11;YoY25,01/-70,5;Năm15,17/0,94/1.868giữnguyên |
| RSSthật2lượt |6,993s/5,302s;7HTTP/7feedmỗilượt;300bài | Bàimới4rồi0;matched3;analyzed0khôngcótinphùhợpmớicầnphânloại |
| PhoBERTthật |39,496slầnnạpđầu;0,086/0,134s2mẫusau;rỗng400 | NhãnTíchcực/Trungtính/Tiêucực,khôngphảiđoF1 |
| Qwenbàibáothật |17,234s;0FHSC/2OllamaHTTP/1generation | Hỏimớiđểkhônglấpcache;summaryđãlưuđượcghiriêng |
| Ollamatắtthật |8lượtlocal/cache0FHSC/0Ollama;hỏitựdobáoretryable | Lượttựdoghi1HTTPlỗivà1attemptgeneration;khôngcósuyluậnhoàntất,khôngdiễngiảicounterlàthànhcông |
| Ma trậncuộn |35thao tácconđạt |1440/1024/390,desktopthấp,phím/kéo/vuốt/forced-colors;gomvàoU01 |
| Unittest |344/344,76,988s |Khôngdùngcon số333củalượttrước |

HPGđượcgọituầntựquaFHSC;khôngthayrate limit0,6request/s/phântrang/cache.52requestlần nàykhôngđượcsohiệusuấttrựctiếpvớimốc51vìđiềukiệnhồsơcachekhác. QA5012chạyqua`run.ps1`,RSSschedulertắtvàcontrollergiữleaderlockEODđểđếmrequestkhônglẫnchu kỳtựđộng. CáccalịchHOSE/HNX/UPCOM/nghỉ/bù/nguồntrễdùngđồnghồgiảlậpvàDBriêng.

## PhoBERT: đánh giá độc lập còn thiếu bằng chứng gì?

Checkpointđangdùng:`ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`,SHA-256`1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`.Metadata/configđọcnhãn0negative,1neutral,2positive;max_length256;clean_text_v1;word_segmentation=falsegiữnguyên. [Kiểmtrachi tiết](api/phobert-evaluation-audit.json).

- Trongrepo:khôngcóCSV/testđộclậpđínhkèm,nhưngcónotebookcũvàbáocáosuyluận.
- Bênngoàirepo,đườngdẫntrainđượcmetadatatrỏđến`D:/Sentiment VietNam/final_dataset.csv`:9.903mẫu,cộttext/label;nhãn0có2.022,nhãn1có4.397,nhãn2có3.484. Đây là**toànbộCSV**,khôngphảisốmẫutest. SHA`24fdb2fb04b4a7552bbdd0f5ba317137c0c2e14b278fd1866568b30f6b6e4fdf`.
- Notebookngoàirepođịnhnghĩastratifiedtest_size0,2/random_state42,trênCSVhiện tạisẽcó1.981mẫutest,nhưng**khôngcóoutputđánhgiáđãlưuvàkhôngcómanifesthashsplitgắncheckpoint**. Khôngtựcoiphầnchia lại này làchắcchắnchưadùngtrain/tuning.
- Notebookcũtrongrepocóclassification_reportđãlưuvới2.008mẫutest,cáclớpinpositive408/neutral896/negative704,macro-F1làmtròn0,97. BáocáonàykhôngcóSHAcheckpoint/dataset,nhãnpos/negđanginđảothứtựso vớiánhxạđãxácnhận;khôngchuyểncácsốnàythànhkếtquảcheckpointmới.
- `D:/Sentiment VietNam/phobert_finetuned.pth`cóSHA`2d6a8fa589d4f44d982a622a297a88ae19b0def286433d1f2440962ff01e9bd3`,**khác**modelđangdùng;`D:/phobert_finetuned.pth`mớikhớpSHAđangdùng.Khôngnạpthaycheckpointhoặcthaysuyluận.

Do đóN05vẫn“Chưa kiểm được”:cầnmanifest/testIDhoặctậpheld-outcónhãnngườigán,đúngphiênbảnCSV/tiềnxửlývàchứngcứnókhôngdùngtrain/tuningcủacheckpointnày. **n_test_verified,macro-F1,confusion_matrixđểnulllàcốý**. KhôngdùngnhãnPhoBERTtựdựđoánlàmđápán,khôngsuymatrậnnhầmlẫntừchỉsốlàmtròn.

## Bằng chứng và lệnh chạy

```powershell
cd 'D:\Graduate project\Graduate project'
.\run.ps1
& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest discover -s tests -q
& "$env:USERPROFILE\.venv\Scripts\python.exe" -m unittest tests.test_display_result_consistency -v
```

Cácscriptthựctếở[scripts](scripts);Playwrightcủaphiênnàyqua`PYTHONPATH=C:/Users/ASUS-PRO/AppData/Local/Temp/ai-stock-browser-qa`.Scriptmutation/lịchchỉdùngQA,khôngchạyvàoDBcánhân. Lỗiharnessbanđầu(assertđườngdẫnnesting/routecallback)đãđượcsửavàchạylại;khôngđượcđếmthànhlỗisảnphẩm. Gitdiffđượcđốichiếuvớibảnchụptrướclượt,khôngresetthayđổicủangườidùng.

## Hai cặp ảnh trước/sau

### M04 — PVD01/12/2026

![M04 trước](images/M04-before.png)

Trước: dòngPVD01/12hiện“Theodõi”dùpayloadkhôngcóhànhđộngvàsignalsrỗng.

![M04 sau](images/M04-after.png)

Sau: cùngdòng/cùngJSONhiện“Khôngcótínhiệukíchhoạt”;PVD30/11cóWATCHtườngminhvẫn“Theodõi”.

### F04 — PVD20/11/2026,BCTCQ3/2026

![F04 trước](images/F04-before.png)

Trước: dảiCơbản51nhưngnhậnxét28/100,dùnghaibộđiểm.

![F04 sau](images/F04-after.png)

Sau: nhậnxétvàdảiđiểmcùng51,giữgiá/ngày/BCTC/tổngđiểm;haiảnhscroll381,1440×900.
'''
(OUT/'report.md').write_text(report,encoding='utf-8')
# Keep original report at its original directory depth so its old links remain usable.
shutil.copy2(OUT/'before/report.md',OLD/'report-before-20261203.md')
prefix=OUT.name+'/'
def root_link(m):
 t=m.group(2)
 if t=='../report-before-20261203.md':t='report-before-20261203.md'
 elif not t.startswith(('http:','https:','#','/')):t=prefix+t
 return '['+m.group(1)+']('+t+')'
main=re.sub(r'\[([^\]]*)\]\(([^)]+)\)',root_link,report)
(OLD/'report.md').write_text(main,encoding='utf-8');print('UPDATED REPORT',dict(counts),'not_rerun0; fingerprint',short)
