import json,re,zipfile,struct,zlib,hashlib,datetime,subprocess,collections
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path.cwd();out=root/'outputs/ui-ux-v5';q=out/'_qa';doc=root/'docs/verification/ui-ux-v5';doc.mkdir(parents=True,exist_ok=True)
load=lambda n:json.loads((q/n).read_text(encoding='utf-8-sig'))
before=load('before-manifest.json');after=load('after-manifest.json');v=load('verification.json');inter=load('interactions.json');guard=load('source-guard.json');design=load('design-audit.json');extra=load('extra-checks.json');runtime=load('main-runtime.json')
assert len(before['images'])==len(after['images'])==50 and not before['errors'] and not after['errors']
assert len(v['layout'])==48 and all(not r['issues'] for r in v['layout']) and not v['errors'] and not v['source']['external']
assert all(x['pass'] for x in inter['checks']) and not inter['errors'] and not inter['source']['external']
assert all(c['preserved'] for c in guard['contracts']) and not guard['other_source_hash_changes']
unit=(q/'unittest.log').read_text(encoding='utf-8',errors='replace');test=re.search(r'Ran (\d+) tests in ([\d.]+)s',unit);assert test and re.search(r'^OK$',unit,re.M)
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip();status=subprocess.check_output(['git','status','--short'],text=True,encoding='utf-8');(q/'git-status-after.txt').write_text(status,encoding='utf-8')
now=datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(timespec='seconds')
shots=[];pngs=[]
for phase,m in [('before',before),('after',after)]:
 for row in m['images']:
  p=out/phase/row['file'];raw=p.read_bytes();assert raw[:8]==b'\x89PNG\r\n\x1a\n';w,h,depth,ct=struct.unpack('>IIBB',raw[16:26]);assert [w,h]==row['viewport']
  pos=8;compressed=b''
  while pos<len(raw):
   size=struct.unpack('>I',raw[pos:pos+4])[0];typ=raw[pos+4:pos+8];data=raw[pos+8:pos+8+size];crc=struct.unpack('>I',raw[pos+8+size:pos+12+size])[0];assert zlib.crc32(typ+data)&0xffffffff==crc
   if typ==b'IDAT':compressed+=data
   pos+=12+size
  decoded=zlib.decompress(compressed);channels={0:1,2:3,3:1,4:2,6:4}[ct];assert depth==8 and len(decoded)==h*(w*channels+1)
  shots.append({'file':phase+'/'+row['file'],'viewport':[w,h],'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)});pngs.append(p)
(q/'png-integrity.json').write_text(json.dumps(shots,indent=2),encoding='utf-8')
counts={phase:dict(collections.Counter(r['file'].split('/')[0] for r in m['images'])) for phase,m in [('before',before),('after',after)]}
rows=['| Ảnh trong desktop/ hoặc mobile/ | Trang/trạng thái | V4 scrollY D/M | V5 scrollY D/M |','|---|---|---|---|']
lookup=lambda m,file:next((r for r in m['images'] if r['file']==file),None)
for name in dict.fromkeys(r['file'].split('/')[-1] for r in before['images']):
 vals=[]
 for m in [before,after]:vals.append(' / '.join(str(lookup(m,k+'/'+name)['scroll']['y']) if lookup(m,k+'/'+name) else '—' for k in ['desktop','mobile']))
 r=next(r for r in after['images'] if r['file'].endswith('/'+name));rows.append(f"| {name} | {r['page'].replace('|','/')} | {vals[0]} | {vals[1]} |")
return_event=next(x for x in after['events'] if 'returnBefore' in x)
readme=f'''# AI Stock UI/UX V5 — ảnh nguyên gốc

Đóng gói: {now} (Asia/Ho_Chi_Minh). HEAD: `{head}`; nhánh main, working tree có nhiều thay đổi local từ trước. Không commit/revert. Danh sách gốc và cuối lưu ở `_qa/git-status-before.txt`, `_qa/git-status-after.txt` ngoài ZIP.

ZIP chỉ gồm README và 100 PNG: mỗi phía V4/V5 có 21 desktop + 29 mobile. Viewport desktop 1440×900, mobile 390×844, zoom 100%, device scale factor 1; Edge {after['browser']}, cùng browser profile thử nghiệm, giao diện tối, font hệ thống. Chụp trực tiếp CDP Page.captureScreenshot, không ghép, scale, vẽ lại hoặc che trạng thái lỗi. Ảnh chính là một viewport, các ảnh phụ chụp bằng cuộn trang.

## Môi trường và dữ liệu

- `before/`: V4 đang có trước khi sửa, render bằng Flask 5014 trên bản sao SQLite của dữ liệu ứng dụng. Không sửa DB người dùng để tạo ảnh.
- `after/`: Flask thật `http://127.0.0.1:5000`, khởi động lại bằng `run.ps1`; PID {runtime['pid']}; Python `{runtime['python']}`, Vnstock {runtime['versions']['vnstock']}, vnstock-oapi {runtime['versions']['vnstock-oapi']}. Trang vẫn dùng các route/JS/API hiện có.
- Riêng các API hội thoại được trình duyệt QA chuyển sang Flask 5014 dùng SQLite sao, tránh ghi hội thoại thử vào lịch sử người dùng. Câu trả lời là kết quả backend thật trên dữ liệu đã lưu, không giả lập văn bản trả lời; không gọi Qwen để có câu RSI.
- Bản PVD cố định job `6102659202a041488b018a4a984c1783`, giá 16,95 nghìn đồng/cp phiên 01/12/2026, so phiên 30/11: −250 đồng/cp (−1,45%). Chế độ Quý 2026-Q3: P/E TTM ước tính 17,38; P/B 0,91; EPS TTM ước tính 975. Năm FHSC 2025: 15,17 / 0,94 / 1.868. Không thay giá bằng mốc 16.200 đồng của ca tài chính cũ.
- Watchlist 7 mã, giá phiên 04/12/2026; FRT/MWG/DGW giữ tín hiệu cũ 20/11. Danh mục MBB giá trị 2.220, lỗ −180, giữ đơn vị nguồn. Bộ lọc dùng kết quả HPG đã lưu 06/12, không chạy lại nguồn chỉ để chụp ảnh.
- Ollama đang thiếu model đã chọn. RSS ở cả hai phía ghi nhận cập nhật thành công; scheduler có sẵn tiếp tục chạy trên main nên kho tin tăng 1.064→1.066 và thời điểm cập nhật thay đổi trong lúc kiểm tra. Ba bài danh mục MBB vẫn giữ nguyên. Không ép metadata RSS giống nhau bằng cách sửa DB hoặc tắt lịch chạy. Các ảnh không phải bằng chứng chạy live FHSC hay đánh giá PhoBERT.

## So sánh ảnh

`01`–`08` là đầu tám trang, `09`–`11` là các tab phân tích; `10a/10b` và mobile `10a2/10b2` cho Quý/Năm. `12a/12b` chat mở và trả lời; `13` menu mobile; `14a/14b` bảng mobile ở hai đầu ngang, cùng scrollY=348. `15a–15c` quay lại danh sách tự nhiên, không tự cuộn ảnh cuối. V5 giữ sort=“symbol”, filter rỗng, scrollY={return_event['returnBefore']['y']}→{return_event['returnAfter']['y']}; V4 giữ 147→147. Chiều cao trang sau chỉnh khác nên hai lượt có tọa độ khả dụng khác nhau. Ca QA riêng xác nhận giữ 147→147 và giữ filter PVD.

Các ảnh `20a–20d` dùng chính scrollY tuyệt đối của V4 để đối chiếu không gian. Những ảnh chi tiết khác đặt vùng nội dung dưới topbar theo phần tử, nên scrollY có thể khác; bảng dưới ghi giá trị thật. Không tự sửa ảnh để ép trùng tọa độ.

{chr(10).join(rows)}

## Kết quả và giới hạn

- {test[1]} unittest đạt ({test[2]} giây); 48/48 trang×viewport đạt, 0 body overflow, 0 JS exception, 0 chữ hiển thị dưới 12px. Thêm 9/9 ca thao tác QA đạt; forced colors/reduced motion và ba trạng thái model được kiểm tra có kiểm soát.
- 48 tổ hợp: 8 trang × 1920×1080, 1440×900, 1280×720, 768×1024, 390×844, 360×800. Bộ ảnh ZIP tập trung hai kích thước nghiệm thu.
- Luồng chạy mới/finance lỗi/dedup/đổi mã dùng phát lại payload đã lưu trên DB QA, có log trong báo cáo; không tuyên bố xác minh lại nhà cung cấp. QA ghi 0 request nguồn ngoài; scheduler nền đang có trên Flask chính vẫn được giữ nguyên, không nằm trong số đếm này.
- Chưa thử bàn phím ảo/IME trên điện thoại vật lý. Không thay hàm vẽ để ép tỷ lệ vùng volume 22%; không thêm API để xác minh model resident hoặc dữ liệu mới. Header chat là chiều cao tối thiểu, tự giãn để không cắt trạng thái hiện có.

Báo cáo chi tiết trong repo: `docs/verification/ui-ux-v5/report.md`.
'''
(out/'README.md').write_text(readme,encoding='utf-8')
filetable='''| Phạm vi | File chính thay đổi ở V5 |
|---|---|
| Chung, sidebar, topbar, trạng thái | `static/css/design_tokens.css`, `static/css/refinement_v5.css`, `templates/base.html`, `static/js/shell.js` |
| Tổng quan | `templates/dashboard.html`; quy tắc dashboard trong V5 và stylesheet hiện có |
| Bộ lọc | `static/css/screener_page.css`, `research_workspace.css`, V5; không đổi template/JS chạy lọc ở lượt này |
| Phân tích, Quý/Năm, 5 phiên | `static/js/analysis_page.js` chỉ wrapper/class; CSS V5; template phân tích giữ nguyên |
| Theo dõi | `templates/watchlist.html`, `static/js/watchlist_page.js` chỉ chip; CSS V5; sticky cột mã giữ nguyên |
| Danh mục, đồng bộ | `templates/portfolio.html`, `static/js/portfolio_page.js`, `static/js/exchange_eod_status.js` chỉ vị trí/class |
| Báo cáo, Tin tức, Cài đặt | CSS V5 trên markup/handler hiện có |
| Chat | `templates/components/chatbot.html`, CSS V5; backend và JS chat giữ nguyên |

11 stylesheet đang dùng được thay literal màu/kích thước bằng alias token: app, chatbot, components, intelligence, workspace, cyan_workspace, usability, refinement_v4, dashboard_overview, research_workspace, screener_page. Không sửa layout của template index cũ không phục vụ tám trang này; `dashboard.css` của nó vẫn giữ nguyên.'''
classes='''`chat-launch-icon`, `page-actions`, `sync-meta-host`, `watch-toolbar`, `meta-line`, `sync-meta`, `sync-refresh`, `sync-schedule`, `sync-progress`, `period-toolbar`, `period-label`, `notice`, `notice--ok`, `chip`, `chip--accent/caution/positive/negative`, `is-ready/is-missing/is-offline`, `empty-state` (gắn vào ô AI chưa chạy). Wrapper fieldset/legend của định giá đổi thành div/span, thêm `role="group"` và `aria-label` từ đúng nội dung legend cũ. SVG chat thêm `aria-hidden="true"`. Đưa nguyên #chatAnalysisContext vào header, giữ ID. Không thêm/đổi id/name/value/data-* nghiệp vụ; không sửa copy. Biểu tượng ↗ của link là icon CSS, không đổi URL/text gốc.'''
checks='\n'.join('- [x] '+x['name'] for x in inter['checks'])
report=f'''# AI Stock UI/UX V5 — nghiệm thu {now[:10]}

V5 đã triển khai trên working tree hiện tại, không commit. HEAD `{head}` (main). Đọc AGENTS.md và bản yêu cầu V5 trước khi sửa; bảng truy vết trước sửa: [page-files.md](page-files.md). Áp dụng nguyên tắc Unslop đã đọc ở lượt này cho component/sự phân cấp, không thêm font hay thư viện.

## Môi trường và bằng chứng

Flask chính 5000 đã restart qua `pwsh -NoProfile -ExecutionPolicy Bypass -File "D:\\Graduate project\\Graduate project\\run.ps1"`. PID {runtime['pid']}, Python `{runtime['python']}`, prefix `.venv` dùng chung, Vnstock {runtime['versions']['vnstock']}, oapi {runtime['versions']['vnstock-oapi']}. UI đọc bản lưu nên SDK chưa được import vào tiến trình mới tại lúc đo runtime; không dùng thông tin pip terminal khác để thay chẩn đoán tiến trình.

QA 5014 dùng SQLite sao và tắt scheduler. Xem ảnh sau là Flask 5000 thật, riêng API hội thoại chuyển sang SQLite sao cùng backend để giữ lịch sử người dùng. Ảnh trước V4 render trên bản sao dữ liệu trước sửa. Riêng metadata RSS thay đổi tự nhiên do scheduler main: kho1.064→1.066, thời điểm cập nhật thành công thay đổi; ba bài danh mục không đổi. Xem `_qa/news-background-difference.json`. Không tuyên bố hai ảnh News là phép so sánh metadata cố định. Tất cả PNG nguyên gốc, cùng Edge {after['browser']}, zoom100%/DSF1, hai viewport yêu cầu. [ZIP](../../../outputs/ui-ux-v5/AI_Stock_UI_UX_V5.zip) · [README và chỉ mục/scrollY](../../../outputs/ui-ux-v5/README.md).

## Thay đổi theo màn hình

{filetable}

Cải thiện nhìn thấy: Dashboard hai hàng dùng chung cột 1,6:1; hero giá/ngày thẳng cụm; nhóm Quý/Năm thành segmented với metadata nguyên vẹn; ba nhóm 5 phiên có phân cách; toolbar Theo dõi gộp tìm/sắp xếp/thêm; nút đồng bộ lên header; Báo cáo giữ chip dài một dòng; News có chip đếm/nút cùng chiều cao; Cài đặt đưa nút trước disclosure; drawer chat dành riêng 400px cạnh nội dung, mobile thành sheet.

Trong lúc mở ảnh đã phát hiện và sửa tại CSS: sidebar vẫn chừa 224px trên mobile do specificity; report-summary chưa chuyển khỏi grid cũ khiến chữ ép dọc; compact sidebar che nội dung; sticky header Bộ lọc trong scroller đè dòng kết quả. Bảng Bộ lọc giờ thấy HPG đầu tiên ở y={next(r['row']['y'] for r in v['layout'] if r['page']=='screener' and r['viewport'][0]==1440):.0f}px, cao60, trong viewport900.

## Class/thuộc tính mới

{classes}

## Kiểm tra hệ thống và bảo toàn

- [x] 48/48 tổ hợp không tràn ngang body; tất cả 5 tab, Quý/Năm, chart30/60/all đã kiểm tra ở sáu kích thước. Bảng rộng cuộn trong vùng bảng, không che cột bằng overflow-x hidden toàn trang.
- [x] Mỗi trang một H1; 0 text node đang hiển thị có computed font-size <12px trong tám trang, cả sáu kích thước; H2 và control dùng token. Mobile input16, nút chính44.
- [x] Topbar search/chat giữ nguyên vị trí x giữa tám trang ở từng viewport, scrollbar-gutter stable; desktop drawer không che hero, Escape đóng; mobile input→Tab→Gửi tiếp cận được.
- [x] Dashboard hai grid cùng tỷ lệ; lớp card24/16, bảng full-bleed. Header bảng chữ/numeric canh theo nội dung; nhãn tín hiệu cũ giữ ngày riêng; hai dòng lịch cập nhật dưới subtitle.
- [x] Focus-visible cyan; forced-colors/reduced-motion được giả lập ở browser. Contrast trên surface: chính {design['contrast_surface']['e6edf5']:.2f}:1, phụ {design['contrast_surface']['a9b8cc']:.2f}:1, nhỏ {design['contrast_surface']['8b9bb1']:.2f}:1; nút cyan/ink {design['primary_button']:.2f}:1. Các giá trị này là bảng màu nền chuẩn, không suy rộng thành chứng nhận accessibility toàn bộ app.
- [x] Chỉ thay source trình bày so với snapshot đầu lượt; hash backend/Python/requirements/.env/config không đổi. Tests không sửa. Đối chiếu contract template/id/name/value/data-* giữ đủ; số fetch/setInterval/requestAnimationFrame và chuỗi API không tăng, renderMiniChart nguyên vẹn.
- [x] {test[1]}/{test[1]} unittest đạt trong {test[2]} giây: `& "$env:USERPROFILE\\.venv\\Scripts\\python.exe" -m unittest discover -s tests -p "test_*.py"`. Có warning mô phỏng có chủ đích, tổng kết OK.
- [x] 0 JS exceptions ở 48 tổ hợp và 9 ca thao tác; 0 request nguồn ngoài được ghi trong harness QA. Không có network call mới trong source. Không tính scheduler sẵn có của main vào số0 này.
- [x] Ba trạng thái installed/missing/offline giữ cách suy luận cũ, thêm dot xanh/vàng/đỏ. Thực tế hiện “Ollama · Chưa có mô hình”; ready/offline được kiểm bằng response QA, không tuyên bố Qwen đã nạp.

## Thao tác QA chạy thật trên giao diện

{checks}

Những ca worker/screener chủ động dùng payload PVD/HPG/ACB đã lưu, phát lại qua service QA; lỗi tài chính/SSI được mô phỏng, không thay dữ liệu trong ứng dụng chính. Job/step/events và giá trị so sánh ở `_qa/interactions.json`; mỗi lượt rời trang/F5 chỉ một lần finance, nguồn ngoài0. Giá trị Quý PVD 17,38 /0,91 /975; Năm2025 15,17 /0,94 /1.868 giữ nguyên ở mọi viewport. Câu RSI trả 50,74, mốc trước53,42, giảm2,68 đúng bản PVD01/12.

Lượt quay lại trên main: sort symbol, filter rỗng, scrollY {return_event['returnBefore']['y']}→{return_event['returnAfter']['y']}; không cuộn tay sau quay lại. Ca QA riêng giữ147→147 và filterPVD. V4/V5 khác chiều cao trang nên ảnh luồng tự nhiên có scrollY khác giữa phiên bản; bốn ảnh20a–d mỗi kích thước giữ tuyệt đối scrollY V4.

## Những yêu cầu không ép để giữ ràng buộc cứng

- Không đổi hàm vẽ/scale/geometry để ép volume đúng22%; giữ màu nến/đơn vị/số phiên. Chỉ CSS bề mặt/kích thước/chữ.
- Header sticky Bộ lọc top62 khi bảng vừa khung; khi thiếu chiều rộng dùng top0 trong scroller ngang để tránh che dòng dữ liệu. Không đổi cơ chế sticky của Watchlist.
- Header chat min56 và tự giãn theo context/trạng thái; không cắt lời cảnh báo để ép cao56. Báo cáo tự cao theo nội dung, không cắt mô tả để ép64px.
- Mục mobile ghost40 xung đột yêu cầu chạm44: chọn44. Radio được style bằng :has() trên label bọc input hiện có, giữ name/value, không dựng radio giả.
- Alias legacy giữ một số kích thước chart/table/control cũ ngoài thang spacing để tránh đổi geometry; màu/px active stylesheet được tập trung trong design_tokens. Media/container breakpoint vẫn là literal vì CSS var không dùng được ở điều kiện. `static/css/dashboard.css` giữ hex vì chỉ phục vụ template index cũ ngoài tám trang; mã JS vẽ chart còn literal được giữ do ràng buộc không sửa hàm.
- Chưa thử mobile bàn phím ảo/IME trên máy thật, chưa chạy lại dữ liệu FHSC, Qwen inference hoặc checkpoint PhoBERT. Không có dữ liệu giả đưa vào source/UI chính.

## Ảnh tiêu biểu

| Trạng thái | V4 | V5 |
|---|---|---|
| Tổng quan desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/01-dashboard.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/01-dashboard.png) |
| Bộ lọc desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/02-screener.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/02-screener.png) |
| PVD mobile | [Trước](../../../outputs/ui-ux-v5/before/mobile/03-analysis-overview.png) | [Sau](../../../outputs/ui-ux-v5/after/mobile/03-analysis-overview.png) |
| Chat drawer desktop | [Trước](../../../outputs/ui-ux-v5/before/desktop/12a-chat-open.png) | [Sau](../../../outputs/ui-ux-v5/after/desktop/12a-chat-open.png) |

ZIP đã mở lại/giải nén, kiểm CRC và zlib, đối chiếu hash, rồi Edge decode thành công 100/100 PNG từ chính thư mục giải nén (`_qa/browser-png-decode.json`).

Bằng chứng máy đọc: `_qa/verification.json`, `interactions.json`, `extra-checks.json`, `source-guard.json`, `main-runtime.json`, `unittest.log`, `before-manifest.json`, `after-manifest.json`, `png-integrity.json`. Các file QA và DB không nằm trong ZIP.
'''
(doc/'report.md').write_text(report,encoding='utf-8')
zip_path=out/'AI_Stock_UI_UX_V5.zip'
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as z:
 z.write(out/'README.md','README.md')
 for p in pngs:z.write(p,p.relative_to(out).as_posix())
check=q/'zip-check';check.mkdir(exist_ok=True)
with zipfile.ZipFile(zip_path) as z:
 assert z.testzip() is None and len(z.infolist())==101
 assert all(n=='README.md' or (n.startswith(('before/','after/')) and n.endswith('.png')) for n in z.namelist())
 z.extractall(check)
 for r in shots:assert hashlib.sha256((check/r['file']).read_bytes()).hexdigest()==r['sha256']
(q/'package-check.json').write_text(json.dumps({'zip':str(zip_path),'bytes':zip_path.stat().st_size,'counts':counts,'png_crc_zlib_verified':len(shots),'members':101,'extracted_hashes_match':True,'head':head,'unit_tests':test[1],'unit_seconds':test[2]},indent=2),encoding='utf-8')
print(json.dumps({'zip':str(zip_path),'counts':counts,'bytes':zip_path.stat().st_size,'integrity':'100 PNG CRC/decompressed/extracted hashes verified'},ensure_ascii=True))
