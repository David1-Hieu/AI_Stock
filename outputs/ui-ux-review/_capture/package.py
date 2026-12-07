from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
import json,zipfile,io,hashlib,subprocess,struct,zlib
from playwright.sync_api import sync_playwright
O=Path('outputs/ui-ux-review');C=O/'_capture';m=json.loads((C/'manifest.json').read_text(encoding='utf-8'));pres=json.loads((C/'preservation-check.json').read_text(encoding='utf-8'));images=m['images'];end=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));status=subprocess.check_output(['git','status','--short'],text=True,encoding='utf-8').splitlines();counts=Counter(s[:2] for s in status)
intro='''# AI Stock — bộ ảnh giao diện hiện có

- Repo: `D:\Graduate project\Graduate project`; web thật `http://127.0.0.1:5000` (Flask PID 30152).
- Git HEAD: `HEAD_VALUE`. Working tree không sạch: MODIFIED_COUNT mục modified, UNTRACKED_COUNT mục untracked tại lúc đóng gói. Ảnh ghi nhận HEAD cộng các chỉnh sửa local có sẵn. Lượt này không sửa mã nguồn, CSS, template hay cấu hình; kiểm tra hash nguồn trước/sau không có sai khác.
- Chụp ngày **06/12/2026**, múi giờ Asia/Ho_Chi_Minh. Bắt đầu START_VALUE, đóng gói END_VALUE.
- Trình duyệt **BROWSER_VALUE**, Edge headless, zoom mặc định **100%**, device scale factor **1**, dark theme hiện có. Desktop **1440×900**, mobile **390×844**. Mobile là viewport hẹp của cùng trình duyệt, không giả lập một mẫu điện thoại riêng.
- PNG trực tiếp đúng một viewport; không ghép, resize, sửa chữ/màu/CSS hay giấu thanh cuộn. Chờ font, biểu đồ và dữ liệu. Ảnh phụ là khung hình sau khi cuộn/chuyển tab, không phải full-page thu nhỏ.

## Dữ liệu và trạng thái

- Phân tích chính: **PVD**, job `6102659202a041488b018a4a984c1783`, giá phiên **01/12/2026 = 16,95 nghìn đồng/cp**, kết quả lưu lúc **17:12:50 01/12/2026**. Cùng bản đã lưu cho hai viewport, không bấm chạy phân tích/làm mới.
- Quý **2026-Q3**, EPS TTM **2025-Q4–2026-Q3**; ngày giá **01/12/2026**, giá **16.950 đồng/cp**, nguồn giá FHSC, bổ sung từ BCTC đã đối chiếu. UI: P/E TTM ước tính **17,38 lần**, P/B **0,91 lần**, EPS TTM ước tính **975 đồng/cp**. Năm **2025**, FHSC: **15,17 / 0,94 / 1.868 đồng/cp**, giữ thông báo ngày giá FHSC chưa xác minh.
- Theo dõi 5 phiên PVD: **23/11/2026 → 01/12/2026**; điểm kỹ thuật **24,0 → 50,0**, chênh **+26,0 điểm**, tổng điểm **63,4**, tín hiệu **Theo dõi**.
- Danh sách 7 mã HPG, SSI, ACB, PVD, FRT, MWG, DGW; giá phiên **04/12/2026**; tín hiệu FRT/MWG/DGW cũ **20/11**. Bộ lọc dùng kết quả **HPG** đã lưu lúc **16:42:57 06/12/2026**, không chạy mới (các chip nhập mặc định phía trên không phải một lượt lọc mới). Danh mục: vị thế MBB. VNINDEX/VN30: phiên **04/12/2026**.
- Tin tức: 3 tin MBB đã lưu, kho RSS 1.050 tin; chụp nguyên cảnh báo một số nguồn lỗi. Cài đặt không hiện giá trị API key/token/tài khoản riêng nên không cần che ảnh.
- **Riêng ảnh Chat 12a/12b ở cả hai thư mục dùng SQLite sao tách biệt trên 5012, cùng mã nguồn**: API Chat được chuyển tới bản sao chứa đúng bản PVD trên, trang/static vẫn từ Flask 5000. Không có dữ liệu giả; việc tạo/gửi hội thoại không ghi vào DB chính. Bấm gợi ý RSI thật và nhận: RSI(14) **50,74**, giảm **2,68** từ **53,42** phiên 30/11. Ollama báo **chưa tìm thấy mô hình đã chọn**; câu trả lời là tra cứu trực tiếp, không chứng minh Qwen đã sinh câu trả lời.
- Không sửa dữ liệu thủ công. Trong lúc web hoạt động, cơ chế có sẵn vẫn ghi metadata: 24 dòng VNINDEX/VN30 chỉ đổi `captured_at` (OHLCV không đổi), trạng thái refresh và một lượt scheduler RSS. Bản phân tích, điểm, watchlist, vị thế và số dòng giá không đổi. Không xóa/khôi phục DB để che các ghi nhận vận hành này.

## Thao tác đối chiếu

- `desktop/15a → 15b → 15c`: không lọc mã, sắp xếp **Mã A–Z**, cuộn đến **scrollY=147 px** có PVD; bấm mã PVD rồi **← Danh sách theo dõi**. Ảnh cuối không tự cuộn lại hoặc đặt lại bộ lọc. Thực tế giữ được bộ lọc rỗng, sắp xếp và **147 px**.
- `mobile/14a` và `14b`: cùng **scrollY=348 px**, chỉ kéo ngang vùng bảng từ đầu tới cuối. Giữ nguyên việc cột mã không còn hiện ở mép cuối theo UI hiện tại.
- `mobile/09` và `09a`: biểu đồ cuộn ngang gốc, ảnh sau kéo đến phiên cuối; không bóp biểu đồ để ghép vào một ảnh.
- `mobile/13`: menu mở bằng nút điều hướng thật, phủ lên nội dung bằng backdrop hiện có.
- Đủ 8 trang và các trạng thái bổ sung yêu cầu. Giữ nguyên lỗi/cảnh báo thực tế; không đánh giá lại độ đúng tài chính hoặc chất lượng mô hình trong lượt ghi nhận UI này.

## Danh mục ảnh

Tên giống nhau trong hai thư mục là một cặp. Ảnh 01–08 ở đầu trang; các hậu tố thể hiện cuộn, đổi tab hoặc trạng thái bổ sung.

| PNG | Desktop | Mobile | Trang / trạng thái |
|---|:---:|:---:|---|
'''
intro=intro.replace('HEAD_VALUE',pres['git_head']).replace('MODIFIED_COUNT',str(counts.get(' M',0))).replace('UNTRACKED_COUNT',str(counts.get('??',0))).replace('START_VALUE',m['captured_at']).replace('END_VALUE',end.isoformat(timespec='seconds')).replace('BROWSER_VALUE',m['browser'])
lines=[intro.rstrip()]
for n in sorted({Path(x['file']).name for x in images}):
 items=[x for x in images if Path(x['file']).name==n];d=any(x['file'].startswith('desktop/') for x in items);mob=any(x['file'].startswith('mobile/') for x in items);lines.append(f'| `{n}` | {"✓" if d else "—"} | {"✓" if mob else "—"} | {items[0]["page"]} |')
lines+=['','## Kiểm tra gói','','**17 ảnh desktop + 25 ảnh mobile**. ZIP chỉ gồm README và các PNG, không có DB, checkpoint, log, cấu hình hay script chụp. Đã kiểm tra CRC, giải nén riêng, đối chiếu hash với ảnh gốc, kiểm tra kích thước PNG và mở giải mã toàn bộ ảnh bằng chính Edge.']
(O/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
files=['README.md']+sorted(x['file'] for x in images);assert len(files)==43 and len(set(files))==43
zp=O/'AI_Stock_UI_UX_Review.zip'
with zipfile.ZipFile(zp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in files:z.write(O/f,f)
checks=[]
with zipfile.ZipFile(zp) as z:
 assert z.testzip() is None;assert sorted(z.namelist())==sorted(files)
 for f in files:
  assert f=='README.md' or (f.startswith(('desktop/','mobile/')) and f.endswith('.png'))
  raw=z.read(f);assert raw==(O/f).read_bytes()
  if not f.endswith('.png'):continue
  assert raw[:8]==b'\x89PNG\r\n\x1a\n';w,h=struct.unpack('>II',raw[16:24]);assert (w,h)==((1440,900) if f.startswith('desktop/') else (390,844));offset=8;idat=[]
  while offset<len(raw):
   size=struct.unpack('>I',raw[offset:offset+4])[0];kind=raw[offset+4:offset+8];payload=raw[offset+8:offset+8+size];crc=struct.unpack('>I',raw[offset+8+size:offset+12+size])[0];assert zlib.crc32(kind+payload)&0xffffffff==crc
   if kind==b'IDAT':idat.append(payload)
   offset+=12+size
  assert zlib.decompress(b''.join(idat));checks.append({'file':f,'size':[w,h]})
 dest=(C/'zip-extracted-check').resolve();assert str(dest).startswith(str(O.resolve())+'\\');z.extractall(dest)
 for f in files:assert (dest/f).read_bytes()==(O/f).read_bytes()
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True);pg=b.new_page();decoded=[]
 for item in checks:
  f=item['file'];pg.goto((dest/f).as_uri(),wait_until='load');dims=pg.locator('img').evaluate('async el=>{await el.decode();return [el.naturalWidth,el.naturalHeight]}');assert dims==item['size'];decoded.append(f)
 b.close()
result={'zip':str(zp.resolve()),'bytes':zp.stat().st_size,'files':len(files),'desktop':17,'mobile':25,'png_browser_decode_and_dimensions':'pass: '+str(len(decoded)),'crc':'pass','extract_and_hash':'pass','checked_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()}
(C/'zip-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
