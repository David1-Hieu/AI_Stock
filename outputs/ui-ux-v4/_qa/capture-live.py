from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json,traceback
from playwright.sync_api import sync_playwright
ROOT=Path.cwd(); OUT=ROOT/'outputs/ui-ux-v4/after'; CAP=ROOT/'outputs/ui-ux-v4/_qa'; BASE='http://127.0.0.1:5000'; JOB='6102659202a041488b018a4a984c1783'
manifest={'captured_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'images':[],'events':[],'errors':[],'network':[]}
def store(): (CAP/'live-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
def event(s,**kw): manifest['events'].append({'event':s,**kw});store();print(s,kw,flush=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);manifest['browser']='Microsoft Edge '+browser.version
 for kind,width,height in [('desktop',1440,900),('mobile',390,844)]:
  context=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=1,color_scheme='dark',locale='vi-VN',timezone_id='Asia/Ho_Chi_Minh')
  page=context.new_page();page.set_default_timeout(15000)
  def chat_proxy(route):
   req=route.request;manifest['network'].append({'size':kind,'method':req.method,'path':req.url.split(':5000')[-1],'backend':'chat SQLite copy 5012'})
   route.fulfill(response=route.fetch(url=req.url.replace(':5000',':5012',1)))
  page.route('**/api/chat/conversations**',chat_proxy)
  def guard(route):
   req=route.request
   if req.method not in ['GET','HEAD','OPTIONS']:
    manifest['errors'].append({'type':'blocked-main-write','method':req.method,'path':req.url.split(':5000')[-1]});store();route.abort()
   else:route.continue_()
  # Register earlier broad route; specific chat proxy takes precedence.
  page.unroute('**/api/chat/conversations**',chat_proxy);page.route('**/api/**',guard);page.route('**/api/chat/conversations**',chat_proxy)
  page.on('pageerror',lambda err:manifest['errors'].append({'size':kind,'type':'javascript','message':str(err)}))
  def ready(selector=None):
   page.evaluate('document.fonts.ready');
   if selector:page.locator(selector).first.wait_for(state='visible',timeout=20000)
   page.wait_for_timeout(900)
  def snap(name,title,note='',selector=None):
   ready(selector);page.wait_for_function('!document.querySelector("[data-ollama-summary]").textContent.includes("Đang kiểm tra")');page.mouse.move(1,1)
   path=OUT/kind/name;page.screenshot(path=str(path),full_page=False,animations='allow')
   record={'file':kind+'/'+name,'page':title,'note':note,'url':page.url,'viewport':[width,height],'scroll':page.evaluate('({x:scrollX,y:scrollY})'),'body_width':page.evaluate('document.documentElement.scrollWidth'),'qa_chat':name.startswith('12')}
   manifest['images'].append(record);store();print('CAPTURE',record['file'],record['scroll'],flush=True)
  def nav(path):
   if width<600 and not page.locator('#sidebar').is_visible():page.locator('#navToggle').click()
   # CSS drawers remain visible by DOM even when transformed offscreen: use toggle when link is offscreen.
   link=page.locator('#sidebar a[href="'+path+'"]')
   box=link.bounding_box()
   if width<600 and (box is None or box['x']<0):page.locator('#navToggle').click()
   link.click();page.wait_for_url(lambda u:u.split('?')[0].split('#')[0]==BASE+path,wait_until='domcontentloaded');ready();page.evaluate('window.scrollTo(0,0)')
  def saved():
   nav('/analysis')
   page.locator('.analysis-context-details>summary').click()
   pvd=page.locator('#analysisRecentList .analysis-recent-link').filter(has_text='PVD')
   pvd.first.wait_for(state='visible');pvd.first.click();page.wait_for_url('**/analysis/PVD**',wait_until='domcontentloaded');ready('#analysisQuote .instrument-price')
   # Pin same immutable successful job for both viewports, if latest recent link differs.
   if 'job='+JOB not in page.url:
    page.goto(BASE+'/analysis/PVD?chart_days=90&job='+JOB+'#overview',wait_until='domcontentloaded');ready('#analysisQuote .instrument-price')
   page.locator('.analysis-context-details').evaluate('e=>e.open=false')
   page.locator('.tab[data-tab="overview"]').click();page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(350)
  def at(selector,offset=95):
   page.locator(selector).first.evaluate('(el,offset)=>window.scrollTo(0,el.getBoundingClientRect().top+scrollY-offset)',offset);page.wait_for_timeout(350)
  try:
   page.goto(BASE+'/',wait_until='domcontentloaded');ready('#marketChart svg')
   snap('01-dashboard.png','Tổng quan thị trường','Dữ liệu thật đã lưu; không cập nhật thủ công.','#portfolioSummary strong')
   if width<600:
    at('.portfolio-primary',75);snap('01a-dashboard-portfolio.png','Tổng quan · danh mục','Cuộn riêng để đọc giá trị và phân bổ.');page.evaluate('window.scrollTo(0,0)')
   nav('/screener');ready('#screeningBody tr');snap('02-screener.png','Bộ lọc cổ phiếu','Kết quả gần nhất đã lưu; không bấm Chạy bộ lọc.')
   if page.locator('#screeningBody').bounding_box()['y']>height-120:
    at('#screeningBody',180);snap('02a-screener-results.png','Bộ lọc · bảng kết quả','Cuộn tới bảng kết quả đã lưu.')
   saved();snap('03-analysis-overview.png','Phân tích PVD · Tổng quan','Bản đã lưu '+JOB+'; giá phiên 01/12/2026.')
   if width<600:
    at('#scoreStrip',80);snap('03a-analysis-overview-details.png','PVD · điểm và tổng quan','Cùng bản đã lưu, cuộn dưới cụm giá.')
   nav('/watchlist');ready('#watchBody tr[data-symbol="PVD"]');snap('04-watchlist.png','Danh sách theo dõi','Giá phiên 04/12/2026; ngày tín hiệu hiển thị riêng.')
   if width<600:
    at('.watchlist-panel .table-wrap',90);page.locator('.watchlist-panel .table-wrap').evaluate('el=>el.scrollLeft=0');snap('14a-watchlist-first-columns.png','Theo dõi · cột đầu','Giữ nguyên scrollY cho cặp ảnh cuộn ngang.')
    pos=page.evaluate('scrollY');page.locator('.watchlist-panel .table-wrap').evaluate('el=>el.scrollLeft=el.scrollWidth');snap('14b-watchlist-last-columns.png','Theo dõi · cột cuối','Cùng scrollY='+str(pos)+'; chỉ cuộn ngang vùng bảng.')
   nav('/portfolio');ready('#portfolioBody tr');snap('05-portfolio.png','Danh mục đầu tư','Vị thế thực hiện có; không chỉnh vị thế.')
   nav('/ai-reports');ready('#reportList');page.wait_for_function('!document.querySelector("#reportList").textContent.includes("Đang tải")');snap('06-reports.png','Báo cáo & tín hiệu','Bản ghi đã lưu; không sinh tín hiệu mới.')
   nav('/news');ready('#portfolioNews');page.wait_for_function('!document.querySelector("#newsStatus").textContent.includes("Đang đọc")');snap('07-news.png','Tin tức & cảm xúc','Tin đã lưu; không bấm cập nhật RSS.')
   if width<600:
    at('#portfolioNews',90);snap('07a-news-articles.png','Tin tức · bài đã lưu','Cuộn tới nội dung tin danh mục.')
   nav('/settings');ready('[data-ollama-summary]');page.wait_for_timeout(700)
   # Settings contains operational text, no editable credential inputs; never log values.
   manifest['settings_credential_input_count']=page.locator('input[type="password"],input[name*="api_key"],input[name*="token"]').count()
   snap('08-settings.png','Cài đặt','Không có khóa/token/tài khoản riêng hiển thị trong các panel này.')
   if width<600:
    at('.setting-item:last-child',90);snap('08a-settings-lower.png','Cài đặt · phần dưới','Cuộn tới mục cuối.')
   saved();page.locator('.tab[data-tab="technical"]').click();ready('#tab-technical svg');at('#tab-technical',80)
   snap('09-analysis-technical.png','PVD · Phân tích kỹ thuật','Biểu đồ giá/khối lượng, trục, chú giải; dữ liệu đã lưu.')
   page.locator('.tab[data-tab="fundamental"]').click();ready('#tab-fundamental .valuation-controls')
   page.locator('input[name="valuationMode"][value="quarter"]').check();at('#tab-fundamental .valuation-controls',85)
   snap('10a-analysis-fundamental-quarter.png','PVD · Cơ bản · Quý','Q3/2026, EPS TTM ước tính; giá phiên 01/12/2026.')
   if width<600:
    at('#tab-fundamental .valuation-values',75);snap('10a2-analysis-quarter-values.png','PVD · Quý · giá trị định giá','Cuộn riêng để đọc đủ P/E, P/B, EPS và đơn vị.')
   page.locator('input[name="valuationMode"][value="year"]').check();at('#tab-fundamental .valuation-controls',85)
   snap('10b-analysis-fundamental-year.png','PVD · Cơ bản · Năm','FY2025; tỷ số FHSC, ngày giá nguồn chưa xác minh.')
   if width<600:
    at('#tab-fundamental .valuation-values',75);snap('10b2-analysis-year-values.png','PVD · Năm · giá trị định giá','Cùng mã, số năm nguồn FHSC.')
   page.locator('.tab[data-tab="monitor"]').click();ready('#tab-monitor .monitor-record');at('#tab-monitor .monitor-record',100 if width>600 else 85)
   snap('11-analysis-five-sessions.png','PVD · Theo dõi 5 phiên','T=01/12/2026; T−5=23/11/2026; chênh điểm, tổng điểm, tín hiệu.')
   page.locator('.tab[data-tab="fundamental"]').click();page.locator('input[name="valuationMode"][value="quarter"]').check();page.evaluate('window.scrollTo(0,0)')
   page.locator('#chatBubble').click();ready('#chatPanel');page.wait_for_function('document.querySelectorAll("#chatQuick button").length>0');page.wait_for_timeout(500)
   snap('12a-chat-open.png','PVD · Chat vừa mở','Chat dùng bản sao SQLite riêng trên 5012; bản phân tích thật sao từ DB chính, không dữ liệu giả.')
   prompt=page.locator('#chatQuick button').filter(has_text='RSI').first
   if not prompt.count():prompt=page.locator('#chatQuick button').first
   event('chat-click',size=kind,prompt=prompt.inner_text());prompt.click();page.wait_for_function('document.querySelector("#chatMessages .assistant") && !document.querySelector("#chatMessages .assistant").textContent.includes("Mình đang đọc")',timeout=45000);page.wait_for_timeout(600)
   snap('12b-chat-answer.png','PVD · Chat đã trả lời','Bấm gợi ý thật trong UI; kết quả đọc bản phân tích đã lưu, ghi hội thoại vào SQLite sao riêng.')
   event('chat-answer',size=kind,text=page.locator('#chatMessages').inner_text())
   page.locator('#chatClose').click()
   if width<600:
    page.evaluate('window.scrollTo(0,0)');page.locator('#navToggle').click();snap('13-navigation-open.png','PVD · Menu điều hướng mobile','Menu mở bằng nút điều hướng hiện có.');page.keyboard.press('Escape')
   else:
    nav('/watchlist');ready('#watchBody tr[data-symbol="PVD"]')
    page.locator('#watchSort').select_option('symbol');page.locator('#watchFilter').fill('');page.wait_for_timeout(400)
    page.evaluate('scrollTo(0,147)');page.wait_for_timeout(150)
    before={'query':page.locator('#watchFilter').input_value(),'sort':page.locator('#watchSort').input_value(),'scroll':page.evaluate('scrollY')}
    snap('15a-return-watchlist-before.png','Luồng quay lại · danh sách trước','Không lọc mã, sắp xếp Mã A–Z; scrollY=147.');page.locator('#watchBody tr[data-symbol="PVD"] .ticker-link').click();page.wait_for_url('**/analysis/PVD**',wait_until='domcontentloaded');ready('#analysisQuote .instrument-price');page.evaluate('window.scrollTo(0,0)')
    snap('15b-return-analysis.png','Luồng quay lại · mở PVD','Mở bằng link mã PVD trong danh sách, không bấm Phân tích.')
    page.locator('.analysis-back-link').click();page.wait_for_url('**/watchlist',wait_until='domcontentloaded');ready('#watchBody tr[data-symbol="PVD"]')
    # Do not scroll, set filters or sort after returning.
    after={'query':page.locator('#watchFilter').input_value(),'sort':page.locator('#watchSort').input_value(),'scroll':page.evaluate('scrollY')}
    snap('15c-return-watchlist-after.png','Luồng quay lại · danh sách sau','Chụp ngay sau khôi phục nội dung; không chỉnh cuộn/bộ lọc.');event('return-flow',before=before,after=after)
   event('completed',size=kind)
  except Exception as ex:
   manifest['errors'].append({'size':kind,'type':'capture','message':str(ex),'traceback':traceback.format_exc()});store();print(traceback.format_exc(),flush=True)
  finally:context.close()
 browser.close();store()

