import os,sys,threading,json,time,copy,requests
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
Q=ROOT/'outputs/ui-ux-v5/_qa';os.environ.update(STOCK_ANALYZE_DB=str(Q/'frozen.sqlite'),EOD_ENABLED='true',NEWS_SCHEDULER_ENABLED='false',AI_STOCK_MANAGED_RUN='0')
# QA renders the actual Flask routes against a snapshot. No provider fetch is needed to inspect saved UI.
external=[];orig=requests.sessions.Session.request
def local_only(self,method,url,*a,**kw):
 if urlparse(str(url)).hostname not in ('127.0.0.1','localhost','::1'):
  external.append({'method':method,'host':urlparse(str(url)).hostname});raise requests.ConnectionError('QA provider access disabled; saved data inspection')
 return orig(self,method,url,*a,**kw)
requests.sessions.Session.request=local_only
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
app=create_app(start_background=False);server=make_server('127.0.0.1',5014,app,threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();BASE='http://127.0.0.1:5014';phase=sys.argv[1] if len(sys.argv)>1 else 'before';out=ROOT/'outputs/ui-ux-v5';records=[];errors=[]
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
  for w,h in [(1440,900),(390,844)]:
   c=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=1,color_scheme='dark',locale='vi-VN',timezone_id='Asia/Ho_Chi_Minh');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));size='desktop' if w==1440 else 'mobile';dest=out/phase/size;dest.mkdir(parents=True,exist_ok=True)
   def snap(file,title):
    p.evaluate('document.fonts.ready');p.wait_for_function('!document.querySelector("[data-ollama-summary]").textContent.includes("Đang kiểm tra")',timeout=15000);p.mouse.move(1,1);p.wait_for_timeout(250);p.screenshot(path=str(dest/file),full_page=False)
    records.append({'file':phase+'/'+size+'/'+file,'title':title,'w':w,'h':h,'scrollY':p.evaluate('scrollY'),'url':p.url});print('SHOT',phase,size,file,flush=True)
   for name,route,ready in [('01-dashboard','/','#marketChart svg'),('02-screener','/screener','#screeningBody tr'),('03-analysis-overview','/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview','#analysisQuote .instrument-price'),('04-watchlist','/watchlist','#watchBody tr[data-symbol="PVD"]'),('05-portfolio','/portfolio','#portfolioBody tr'),('06-reports','/ai-reports','.report-row'),('07-news','/news','.news-card'),('08-settings','/settings','[data-ollama-summary]')]:
    p.goto(BASE+route,wait_until='domcontentloaded');p.locator(ready).first.wait_for(timeout=25000);p.wait_for_timeout(400);p.evaluate('scrollTo(0,0)');snap(name+'.png',route)
    sels=['.page-shell','.workspace-header','.sidebar','.analysis-workbench-head','.analysis-recent','#scoreStrip','.analysis-tabbar','.watchlist-panel .table-wrap','.watch-table tr[data-symbol="PVD"] td:first-child','#screeningBody tr','#marketChart','.portfolio-primary','#newsFilters']
    metrics=p.evaluate('sels=>sels.map(s=>{const e=document.querySelector(s);if(!e)return null;const c=getComputedStyle(e),r=e.getBoundingClientRect();return {selector:s,x:r.x,y:r.y,w:r.width,h:r.height,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,overflowX:c.overflowX,overflowY:c.overflowY,position:c.position,display:c.display,minWidth:c.minWidth,fontSize:c.fontSize,gap:c.gap,padding:c.padding,grid:c.gridTemplateColumns}}).filter(Boolean)',sels);records[-1]['computed']=metrics
   p.goto(BASE+'/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview',wait_until='domcontentloaded');p.locator('#analysisQuote .instrument-price').wait_for();p.wait_for_timeout(350)
   for tab,file in [('technical','09-analysis-technical.png'),('fundamental','10a-analysis-fundamental-quarter.png'),('monitor','11-analysis-five-sessions.png')]:
    p.locator('.tab[data-tab="'+tab+'"]').click();p.wait_for_timeout(150);sel='#tab-'+tab
    if tab=='fundamental':p.locator('input[name="valuationMode"][value="quarter"]').check();sel='#valuationGroup'
    p.locator(sel).evaluate('(el)=>scrollTo(0,el.getBoundingClientRect().top+scrollY-80)');snap(file,tab)
    if tab=='technical':
     scroll=p.locator('.chart-scroll').evaluate('(e)=>({x:e.scrollLeft,w:e.clientWidth,sw:e.scrollWidth})');records[-1]['chart']=scroll
    if tab=='fundamental':
     p.locator('input[name="valuationMode"][value="year"]').check();snap('10b-analysis-fundamental-year.png','fundamental year')
   p.locator('.tab[data-tab="fundamental"]').click();p.locator('input[name="valuationMode"][value="quarter"]').check();p.evaluate('scrollTo(0,0)');p.locator('#chatBubble').click();p.locator('#chatQuick button').first.wait_for();snap('12a-chat-open.png','chat');p.locator('#chatQuick button').filter(has_text='RSI').first.click();p.wait_for_function('document.querySelector("#chatMessages .assistant") && !document.querySelector("#chatMessages .assistant").textContent.includes("Mình đang đọc")');snap('12b-chat-answer.png','chat answer');p.locator('#chatClose').click()
   p.goto(BASE+'/watchlist',wait_until='domcontentloaded');p.locator('#watchBody tr[data-symbol="PVD"]').wait_for();p.evaluate('scrollTo(0,348)' if w==390 else 'scrollTo(0,147)');p.locator('.watchlist-panel .table-wrap').evaluate('e=>e.scrollLeft=0');snap('14a-watchlist-first-columns.png','watch first');p.locator('.watchlist-panel .table-wrap').evaluate('e=>e.scrollLeft=e.scrollWidth');snap('14b-watchlist-last-columns.png','watch last');records[-1]['sticky']=p.locator('tr[data-symbol="PVD"] td:first-child').bounding_box();c.close()
  browser.close()
finally:
 server.shutdown();(Q/(phase+'-audit.json')).write_text(json.dumps({'records':records,'js_errors':errors,'external_attempts':external},ensure_ascii=False,indent=2),encoding='utf-8');print('AUDIT DONE',phase,len(records),'JS',errors,'outbound',external,flush=True)
