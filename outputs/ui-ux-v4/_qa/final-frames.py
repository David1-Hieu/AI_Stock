from pathlib import Path
import json,shutil
from playwright.sync_api import sync_playwright
R=Path.cwd();O=R/'outputs/ui-ux-v4';Q=O/'_qa';M=Q/'live-manifest.json';m=json.loads(M.read_text(encoding='utf-8'));before=json.loads((Q/'before-audit.json').read_text(encoding='utf-8'));fixed=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 for kind,w,h in [('desktop',1440,900),('mobile',390,844)]:
  c=b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,color_scheme='dark',locale='vi-VN');p=c.new_page()
  def proxy(route):route.fulfill(response=route.fetch(url=route.request.url.replace(':5000',':5012',1)))
  p.route('**/api/chat/conversations**',proxy)
  def snap(name,title,note,record_main=True):
   p.evaluate('document.fonts.ready');p.wait_for_function('!document.querySelector("[data-ollama-summary]").textContent.includes("Đang kiểm tra")');p.mouse.move(1,1);p.wait_for_timeout(200);p.screenshot(path=str(O/'after'/kind/name),full_page=False)
   record={'file':kind+'/'+name,'page':title,'note':note,'url':p.url,'viewport':[w,h],'scroll':p.evaluate('({x:scrollX,y:scrollY})'),'qa_chat':False}
   if record_main:m['images']=[x for x in m['images'] if x['file']!=record['file']];m['images'].append(record)
   else:fixed.append(record)
  p.goto('http://127.0.0.1:5000/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#technical',wait_until='domcontentloaded');p.locator('.ohlcv-chart').wait_for()
  if kind=='mobile':
   p.locator('[data-chart-range="all"]').click();p.locator('#tab-technical').evaluate('(el)=>scrollTo(0,el.getBoundingClientRect().top+scrollY-80)');p.wait_for_timeout(150)
   snap('09a-analysis-technical-last.png','PVD · Kỹ thuật · tất cả dữ liệu đã tải','Chọn Tất cả từ OHLCV đã tải, mặc định ở cuối chuỗi; có thể cuộn ngang về lịch sử. Không gọi nguồn mới.')
  for stem,tab,mode,alias in [('09-analysis-technical.png','technical',None,'20a-technical-same-scroll.png'),('10a-analysis-fundamental-quarter.png','fundamental','quarter','20b-quarter-same-scroll.png'),('10b-analysis-fundamental-year.png','fundamental','year','20c-year-same-scroll.png'),('11-analysis-five-sessions.png','monitor',None,'20d-monitor-same-scroll.png')]:
   original=next(x for x in before['records'] if x['file']=='before/'+kind+'/'+stem)
   if tab=='technical' and kind=='mobile':p.locator('[data-chart-range="30"]').click()
   p.locator('.tab[data-tab="'+tab+'"]').click()
   if mode:p.locator('input[name="valuationMode"][value="'+mode+'"]').check()
   p.evaluate('(y)=>scrollTo(0,y)',original['scrollY']);shutil.copyfile(O/'before'/kind/stem,O/'before'/kind/alias)
   snap(alias,'PVD · '+tab,'Cặp bổ sung dùng chính xác cùng scrollY với ảnh trước: '+str(original['scrollY'])+' px. Vị trí nội dung đổi do bố cục gọn hơn.',False)
  if kind=='mobile':
   p.goto('http://127.0.0.1:5000/watchlist',wait_until='domcontentloaded');p.locator('tr[data-symbol="PVD"]').wait_for();p.evaluate('scrollTo(0,348)');wrap=p.locator('.watchlist-panel .table-wrap');wrap.evaluate('e=>e.scrollLeft=0');snap('14a-watchlist-first-columns.png','Theo dõi · cột đầu','Cùng scrollY=348 px với ảnh trước và ảnh cột cuối.');wrap.evaluate('e=>e.scrollLeft=e.scrollWidth');snap('14b-watchlist-last-columns.png','Theo dõi · cột cuối','Cùng scrollY=348 px; cột mã vẫn cố định bên trái.')
  c.close()
 b.close()
M.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8');(Q/'fixed-scroll-manifest.json').write_text(json.dumps(fixed,ensure_ascii=False,indent=2),encoding='utf-8');print('primary',len(m['images']),'fixed-scroll additions',len(fixed),flush=True)
