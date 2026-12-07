from pathlib import Path
import json
from playwright.sync_api import sync_playwright
O=Path('outputs/ui-ux-review');M=O/'_capture/manifest.json';m=json.loads(M.read_text(encoding='utf-8'));B='http://127.0.0.1:5000'
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 def setup(w,h):
  c=b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,color_scheme='dark',locale='vi-VN',timezone_id='Asia/Ho_Chi_Minh');pg=c.new_page()
  def proxy(r):r.fulfill(response=r.fetch(url=r.request.url.replace(':5000',':5012',1)))
  pg.route('**/api/chat/conversations**',proxy);return c,pg
 def shot(pg,kind,name,title,note):
  pg.evaluate('document.fonts.ready');pg.mouse.move(1,1);pg.wait_for_timeout(350);pg.screenshot(path=str(O/kind/name),full_page=False,animations='allow')
  f=kind+'/'+name;m['images']=[x for x in m['images'] if x['file']!=f];m['images'].append({'file':f,'page':title,'note':note,'url':pg.url,'viewport':[1440,900] if kind=='desktop' else [390,844],'scroll':pg.evaluate('({x:scrollX,y:scrollY})'),'qa_chat':False});print('CAPTURE',f,flush=True)
 c,pg=setup(1440,900);pg.goto(B+'/',wait_until='domcontentloaded');pg.locator('#sidebar a[href="/watchlist"]').click();pg.wait_for_url('**/watchlist',wait_until='domcontentloaded');pg.locator('#watchBody tr[data-symbol="PVD"]').wait_for();pg.locator('#watchSort').select_option('symbol');pg.wait_for_timeout(600);pg.mouse.move(1400,600);pg.mouse.wheel(0,600);pg.wait_for_timeout(400)
 before={'query':pg.locator('#watchFilter').input_value(),'sort':pg.locator('#watchSort').input_value(),'scroll':pg.evaluate('scrollY')}
 shot(pg,'desktop','15a-return-watchlist-before.png','Luồng quay lại · danh sách trước','Không lọc mã; sắp xếp Mã A–Z; cuộn thực xuống gần cuối bảng để thấy PVD.')
 pg.locator('#watchBody tr[data-symbol="PVD"] .ticker-link').click();pg.wait_for_url('**/analysis/PVD**',wait_until='domcontentloaded');pg.locator('#analysisQuote .instrument-price').wait_for();pg.wait_for_timeout(1000);shot(pg,'desktop','15b-return-analysis.png','Luồng quay lại · mở PVD','Bấm mã PVD từ danh sách; không chạy lại phân tích.')
 pg.locator('.analysis-back-link').click();pg.wait_for_url('**/watchlist',wait_until='domcontentloaded');pg.locator('#watchBody tr[data-symbol="PVD"]').wait_for();pg.wait_for_timeout(450)
 after={'query':pg.locator('#watchFilter').input_value(),'sort':pg.locator('#watchSort').input_value(),'scroll':pg.evaluate('scrollY')};shot(pg,'desktop','15c-return-watchlist-after.png','Luồng quay lại · danh sách sau','Không cuộn hoặc đặt lại bộ lọc sau khi quay lại.');m['events'].append({'event':'return-flow-final','before':before,'after':after});print('RETURN',before,after,flush=True);c.close()
 c,pg=setup(390,844);pg.goto(B+'/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#technical',wait_until='domcontentloaded');pg.locator('#tab-technical svg').wait_for();pg.wait_for_timeout(900);pg.locator('#tab-technical').evaluate('(el)=>window.scrollTo(0,el.getBoundingClientRect().top+scrollY-80)')
 wraps=pg.locator('#tab-technical').evaluate('el=>[...el.querySelectorAll("*")].filter(x=>x.scrollWidth>x.clientWidth+10&&["auto","scroll"].includes(getComputedStyle(x).overflowX)).map(x=>({tag:x.tagName,cls:x.className,w:x.clientWidth,sw:x.scrollWidth}))');print('CHART SCROLL',wraps,flush=True)
 pg.locator('#tab-technical .chart-scroll').evaluate('el=>el.scrollLeft=el.scrollWidth');shot(pg,'mobile','09a-analysis-technical-last.png','PVD · Kỹ thuật · cuối biểu đồ','Cùng vị trí dọc với ảnh 09; kéo ngang tới phiên cuối trong khung biểu đồ.');c.close();b.close()
m['events'].append({'event':'completed','size':'mobile','note':'Tất cả ảnh đã chụp; timeout trước đó chỉ ở thao tác đóng menu sau ảnh cuối, không làm thiếu ảnh.'})
M.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')

