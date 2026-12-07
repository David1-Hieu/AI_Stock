import os,sys,threading,json,time,copy,requests
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
Q=ROOT/'outputs/ui-ux-v4/_qa';os.environ.update(STOCK_ANALYZE_DB=str(Q/'frozen.sqlite'),EOD_ENABLED='true',NEWS_SCHEDULER_ENABLED='false',AI_STOCK_MANAGED_RUN='0')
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
app=create_app(start_background=False);server=make_server('127.0.0.1',5014,app,threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();BASE='http://127.0.0.1:5014';phase=sys.argv[1] if len(sys.argv)>1 else 'before';out=ROOT/'outputs/ui-ux-v4';records=[];errors=[]
import sqlite3,traceback
from contextlib import ExitStack
from batch_collect import make_stock_row
checks=[];layout=[];network=[];events=[];worker=None
SCENARIO=Q/'checks';SCENARIO.mkdir(exist_ok=True)
def check(name,fn):
 try:detail=fn();checks.append({'name':name,'pass':True,'detail':detail});print('PASS',name,flush=True)
 except Exception as e:checks.append({'name':name,'pass':False,'error':str(e),'traceback':traceback.format_exc()});print('FAIL',name,str(e),flush=True)
def settle(p,sel=None):
 if sel:p.locator(sel).first.wait_for(timeout=25000)
 p.evaluate('document.fonts.ready');p.wait_for_timeout(150)
def go(p,route,sel=None):p.goto(BASE+route,wait_until='domcontentloaded');settle(p,sel)
PVD='/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview'
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
  for w,h in [(1920,1080),(1440,900),(1280,720),(768,1024),(390,844),(360,800)]:
   c=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=1,color_scheme='dark',locale='vi-VN');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
   for name,route,sel in [('dashboard','/','#marketChart svg'),('screener','/screener','#screeningBody tr'),('analysis',PVD,'#analysisQuote .instrument-price'),('watchlist','/watchlist','tr[data-symbol="PVD"]'),('portfolio','/portfolio','#portfolioBody tr'),('reports','/ai-reports','.report-row'),('news','/news','.news-card'),('settings','/settings','[data-ollama-summary]')]:
    go(p,route,sel);info=p.evaluate('({scroll:document.documentElement.scrollWidth,width:innerWidth,height:innerHeight})');info.update(page=name,viewport=[w,h]);layout.append(info);assert info['scroll']<=w,(name,w,info)
    if name=='screener':info['first_row']=p.locator('#screeningBody tr').first.bounding_box()
    if name=='analysis':
     info['header']=p.locator('.analysis-workbench-head').bounding_box();info['tabs']=p.locator('.analysis-tabbar').bounding_box()
     for tab in ['technical','fundamental','monitor','ai','overview']:
      p.locator(f'.tab[data-tab="{tab}"]').click();settle(p);box=p.locator(f'.tab[data-tab="{tab}"]').bounding_box();bar=p.locator('.analysis-tabbar').bounding_box();assert box['x']>=bar['x']-2 and box['x']+box['width']<=bar['x']+bar['width']+2,(w,tab,box,bar)
     if w<=600:
      p.locator('.tab[data-tab="technical"]').click();assert p.locator('[data-chart-range="30"]').get_attribute('aria-pressed')=='true';scroll=p.locator('.chart-scroll').evaluate('e=>({left:e.scrollLeft,width:e.clientWidth,total:e.scrollWidth})');assert scroll['total']<=scroll['width']+2,scroll
      before=len(network);p.locator('[data-chart-range="all"]').click();p.wait_for_timeout(100);s=p.locator('.chart-scroll').evaluate('e=>({left:e.scrollLeft,width:e.clientWidth,total:e.scrollWidth})');assert abs(s['left']-(s['total']-s['width']))<=2,s
      p.locator('[data-chart-range="30"]').click();assert len(network)==before
     p.locator('.tab[data-tab="fundamental"]').click();p.locator('input[value="quarter"][name="valuationMode"]').check();assert p.locator('.valuation-values strong').all_inner_texts()==['17,38','0,91','975'];p.locator('input[value="year"][name="valuationMode"]').check();assert p.locator('.valuation-values strong').all_inner_texts()==['15,17','0,94','1.868']
     assert '25,0%' in p.locator('#tab-fundamental').inner_text() and '-70,5%' in p.locator('#tab-fundamental').inner_text()
    if name=='watchlist':
     wrap=p.locator('.watchlist-panel .table-wrap');wrap.evaluate('e=>e.scrollLeft=e.scrollWidth');p.wait_for_timeout(80);cell=p.locator('tr[data-symbol="PVD"] td:first-child').bounding_box();frame=wrap.bounding_box();assert abs(cell['x']-frame['x'])<2,(w,cell,frame);assert not wrap.evaluate('e=>e.scrollHeight>e.clientHeight+2')
    if name=='news' and p.locator('.news-description-toggle').count():
     btn=p.locator('.news-description-toggle').first;btn.click();assert btn.get_attribute('aria-expanded')=='true';btn.click();assert btn.get_attribute('aria-expanded')=='false'
   # Low-height/compact/mobile navigation retains a reachable final item.
   go(p,'/watchlist','tr[data-symbol="PVD"]');p.locator('#navToggle').click()
   if w<=800:
    p.locator('#sidebar a[href="/settings"]').scroll_into_view_if_needed();assert p.locator('#sidebar a[href="/settings"]').is_visible();p.keyboard.press('Escape');assert p.locator('#navToggle').get_attribute('aria-expanded')=='false'
   else:
    assert p.locator('body').evaluate('e=>e.classList.contains("nav-compact")');assert p.locator('#sidebar a[href="/settings"]').is_visible();p.locator('#navToggle').click()
   print('LAYOUT PASS',w,h,flush=True);c.close()
  checks.append({'name':'48 page/viewport combinations, all tabs, quarter/year, sticky code, native table Y and navigation','pass':True})
  c=browser.new_context(viewport={'width':1440,'height':900},device_scale_factor=1,color_scheme='dark',locale='vi-VN');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:network.append({'method':r.method,'path':urlparse(r.url).path}) if '/api/' in r.url else None)
  def return_flow():
   go(p,'/watchlist','tr[data-symbol="PVD"]');p.locator('#watchSort').select_option('symbol');p.mouse.move(1400,600);p.mouse.wheel(0,600);p.wait_for_timeout(180);before={'filter':p.locator('#watchFilter').input_value(),'sort':p.locator('#watchSort').input_value(),'y':p.evaluate('scrollY')};p.locator('tr[data-symbol="PVD"] .ticker-link').click();p.wait_for_url('**/analysis/PVD**',wait_until='domcontentloaded');settle(p,'#analysisQuote .instrument-price');p.locator('.analysis-back-link').click();p.wait_for_url('**/watchlist',wait_until='domcontentloaded');settle(p,'tr[data-symbol="PVD"]');p.wait_for_timeout(200);after={'filter':p.locator('#watchFilter').input_value(),'sort':p.locator('#watchSort').input_value(),'y':p.evaluate('scrollY')};assert before==after,(before,after)
   p.locator('#watchFilter').fill('PVD');p.locator('tr[data-symbol="PVD"] .ticker-link').click();p.wait_for_url('**/analysis/PVD**',wait_until='domcontentloaded');settle(p,'#analysisQuote .instrument-price');p.locator('.analysis-back-link').click();p.wait_for_url('**/watchlist',wait_until='domcontentloaded');settle(p,'tr[data-symbol="PVD"]');assert p.locator('#watchFilter').input_value()=='PVD';return before
  check('watchlist return preserves nonzero scroll/sort; second return preserves filter',return_flow)
  def chat():
   go(p,PVD,'#analysisQuote .instrument-price');p.locator('.tab[data-tab="fundamental"]').click();p.locator('input[value="quarter"][name="valuationMode"]').check();p.locator('#chatBubble').click();settle(p,'#chatQuick button');assert p.locator('#chatQuick button').count()<=3;start=len(external);p.locator('#chatQuick button').filter(has_text='RSI').first.click();p.wait_for_function('document.querySelector("#chatMessages .assistant") && !document.querySelector("#chatMessages .assistant").textContent.includes("Mình đang đọc")');assert '50,74' in p.locator('#chatMessages').inner_text();assert not p.locator('#chatSuggestions').evaluate('e=>e.open');assert len(external)==start;p.locator('#chatSuggestions summary').click();assert p.locator('#chatQuick button').first.is_visible();p.locator('#chatClose').click();return {'answer':p.locator('#chatMessages').inner_text(),'external_source_requests':len(external)-start}
  check('contextual suggestion answer and conversation-first layout without FHSC',chat)
  # Explicitly replay provider results only for active screening and a fresh background analysis.
  conn=sqlite3.connect(Q/'frozen.sqlite');bundles={}
  for s in ['HPG','PVD']:
   row=conn.execute("SELECT result_json FROM analysis_jobs WHERE symbol=? AND state='complete' ORDER BY finished_at DESC LIMIT 1",(s,)).fetchone();bundles[s]=json.loads(row[0])
  conn.close();state={'delay':2.2,'error':False}
  def valid(s):events.append({'step':'profile-replay','symbol':s});return {'valid':True,'symbol':s,'is_bank':False}
  def tech(s,**kw):events.append({'step':'price-replay','symbol':s});time.sleep(.3);return copy.deepcopy(bundles[s]['technical']),copy.deepcopy(bundles[s]['chart'])
  def full(s,**kw):
   events.append({'step':'finance-replay','symbol':s});time.sleep(state['delay'])
   if state['error']:raise RuntimeError('QA simulated finance timeout')
   return copy.deepcopy(bundles[s])
  def collect(s,**kw):
   if s not in bundles:raise RuntimeError('QA simulated source missing symbol')
   return make_stock_row(s,bundles[s]['technical'],bundles[s]['fundamental'])
  with ExitStack() as stack:
   for target,kwargs in [('services.symbol_validation_service.validate_analysis_symbol',{'side_effect':valid}),('services.analysis_service.build_technical_bundle',{'side_effect':tech}),('services.analysis_service.get_analysis_bundle',{'side_effect':full}),('services.screener_service.collect_one_symbol',{'side_effect':collect}),('services.screener_service._enrich_relative_strength',{'return_value':{}}),('services.screener_service.CACHE_DIR',{'new':Q/'screener-cache'}),('services.screener_service.WEB_RESULT_PATH',{'new':Q/'screener.json'})]:stack.enter_context(patch(target,**kwargs))
   def screener():
    go(p,'/screener','#screeningBody tr');p.locator('#newScreeningSet').click();p.locator('#screenerSymbolInput').fill('HPG,PVD');p.locator('#runScreening').click();p.wait_for_function('!document.querySelector("#runScreening").disabled');assert 'HPG' in p.locator('#screeningBody').inner_text() and 'PVD' in p.locator('#screeningBody').inner_text();assert p.locator('#screenerChips').inner_text()=='';p.locator('#screenerSortSelect').select_option('symbol');p.locator('#screenerSortDirection').click();p.locator('.advanced-filters summary').click();p.locator('#filterFinalMin').fill('99');assert 'Không có mã' in p.locator('#screeningBody').inner_text();p.locator('.advanced-filters summary').click();p.locator('.advanced-filters summary').click();assert p.locator('#filterFinalMin').input_value()=='99';p.locator('#resetScreenerFilters').click();assert 'HPG' in p.locator('#screeningBody').inner_text();p.locator('#screenerSymbolInput').fill('ACB');p.locator('#runScreening').click();p.wait_for_function('!document.querySelector("#runScreening").disabled');assert p.locator('#screenerResultWarning').is_visible();assert 'HPG' in p.locator('#screeningBody').inner_text();return 'HPG/PVD provider replay; ACB simulated failure retained valid results'
   check('screener input/run/filter/sort/partial result and button release',screener)
   def job_lifecycle():
    go(p,PVD,'#analysisQuote .instrument-price')
    with p.expect_response(lambda r:urlparse(r.url).path=='/api/analysis-jobs' and r.request.method=='POST') as registration:p.locator('#refreshAnalysis').click()
    job=registration.value.json()['job']['id'];p.wait_for_function("async id=>{const r=await fetch('/api/analysis-jobs/'+id);const d=await r.json();return d.job.technical_state==='complete'&&d.job.financial_state==='running'}",arg=job);settle(p,'#analysisQuote .instrument-price');p.locator('#sidebar a[href="/watchlist"]').click();p.wait_for_url('**/watchlist',wait_until='domcontentloaded');p.wait_for_timeout(3400);go(p,'/analysis/PVD?chart_days=90&job='+job,'#analysisQuote .instrument-price');p.wait_for_function('document.querySelector("#analysisStatus").textContent.includes("Đã khôi phục")');count=sum(e['step']=='finance-replay' and e['symbol']=='PVD' for e in events);p.reload(wait_until='domcontentloaded');settle(p,'#analysisQuote .instrument-price');assert sum(e['step']=='finance-replay' and e['symbol']=='PVD' for e in events)==count;assert count==1,events;return {'job':job,'profile':sum(e['step']=='profile-replay' for e in events),'finance':count}
   check('price/full registered, navigate away, restore and F5 without second analysis',job_lifecycle)
   def finance_error():
    state['error']=True;go(p,PVD,'#analysisQuote .instrument-price');p.locator('#refreshAnalysis').click();p.wait_for_function('document.querySelector("#analysisStatus").textContent.includes("chưa đầy đủ")',timeout=15000);assert p.locator('.ohlcv-chart').count()==1;assert p.locator('.instrument-price').inner_text()=='16,95';p.locator('.tab[data-tab="fundamental"]').click();assert p.locator('.job-finance-status.error').is_visible();state['error']=False;p.locator('.job-finance-status button').click();p.wait_for_function('document.querySelector("#analysisStatus").textContent.includes("Đã khôi phục")',timeout=15000);return 'simulated finance error retained chart/previous finance, retry recovered'
   check('partial finance error does not remove chart and remains retryable',finance_error)
  # Responsive chat viewport and keyboard focus are browser-level checks, not physical phone evidence.
  p.set_viewport_size({'width':390,'height':844});go(p,PVD,'#analysisQuote .instrument-price');p.locator('#chatBubble').click();p.locator('#chatInput').focus();p.keyboard.press('Tab');assert p.locator('#chatForm button').evaluate('e=>e===document.activeElement');p.keyboard.press('Escape');assert p.locator('#chatPanel').is_hidden();checks.append({'name':'mobile chat input/send keyboard access and Escape','pass':True})
  c.close();browser.close()
finally:
 from services.analysis_jobs import stop_workers
 stop_workers();server.shutdown();result={'checks':checks,'layout':layout,'js_errors':errors,'external_attempts':external,'api_requests':network,'replay_events':events,'mode':'isolated SQLite snapshot; real Flask/JS/CSS; active run tests explicitly replay saved HPG/PVD provider results'};(Q/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print('FINAL',len(layout),'layouts',sum(x['pass'] for x in checks),'pass',sum(not x['pass'] for x in checks),'fail','JS',errors,'external',external,flush=True)
