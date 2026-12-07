"""Controlled browser cases using captured HPG/ACB data; no live FHSC calls."""
import copy,json,os,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
import requests
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));OUT=ROOT/'docs/verification/analysis-resume'
fixtures={'HPG':json.loads((ROOT/'docs/verification/snapshot-history/HPG-full-analysis.json').read_text(encoding='utf8')),'ACB':json.loads((ROOT/'docs/verification/session-change/ACB-after-full.json').read_text(encoding='utf8'))}
tech_gate=threading.Event();full_gates={x:threading.Event() for x in fixtures};fail_next=set();calls=[];active=0;peak=0

def technical(symbol,chart_days=90):
 calls.append(('technical',symbol,chart_days));tech_gate.wait(15);data=fixtures[symbol];return copy.deepcopy(data['technical']),copy.deepcopy(data['chart'][-chart_days:])
def full(symbol,chart_days=90,technical_bundle=None):
 global active,peak
 active+=1;peak=max(peak,active);calls.append(('full',symbol,chart_days))
 try:
  full_gates[symbol].wait(15);data=copy.deepcopy(fixtures[symbol]);data['technical'],data['chart']=technical_bundle
  if symbol in fail_next:fail_next.remove(symbol);data.update(fundamental=None,scoring={'final_score':None},errors={'fundamental':'FHSC HTTP 503 (controlled replay)'})
  return data
 finally:active-=1

results={'mode':'QA replay of captured real HPG/ACB JSON; controlled delays/503; no FHSC calls','cases':{}};errors=[];network=[]
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(tmp)/'qa.sqlite'),'NEWS_SCHEDULER_ENABLED':'false','AI_STOCK_MANAGED_RUN':'0'}),patch('services.analysis_service.build_technical_bundle',side_effect=technical),patch('services.analysis_service.get_analysis_bundle',side_effect=full),patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=lambda s:{'valid':True,'symbol':s,'is_bank':s=='ACB'}),patch('services.price_history_refresh.refresh_universe',return_value={}):
 from app import create_app
 from database import add_watchlist
 from services.analysis_jobs import stop_workers
 from werkzeug.serving import make_server
 from playwright.sync_api import sync_playwright
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 def state(symbol):return requests.get(base+'/api/analysis-state/'+symbol,timeout=10).json()
 def wait(symbol,status='complete'):
  end=time.monotonic()+10
  while time.monotonic()<end:
   v=state(symbol)
   if v['job']['state']==status:return v
   time.sleep(.03)
  raise AssertionError(v['job'])
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(channel='msedge',headless=True);ctx=b.new_context(viewport={'width':1440,'height':900});p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('response',lambda r:network.append({'url':r.url,'status':r.status}) if '/api/analysis-' in r.url else None)
   p.goto(base+'/analysis',wait_until='networkidle');p.locator('#analysisSymbolInput').fill('HPG')
   with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')):p.locator('#analysisSymbolForm button').click()
   p.goto(base+'/watchlist',wait_until='networkidle');first=state('HPG')['job']['id'];assert state('HPG')['job']['technical_state']=='running';tech_gate.set()
   deadline=time.monotonic()+3
   while time.monotonic()<deadline and not any(x[:2]==('full','HPG') for x in calls):time.sleep(.01)
   assert any(x[:2]==('full','HPG') for x in calls);full_gates['HPG'].set();wait('HPG');results['cases']['leave_before_price_no_callback']={'job':first,'service_calls':list(calls)}
   p.locator('a[href="/analysis"]').first.click();p.wait_for_url('**/analysis/HPG*');p.wait_for_selector('#analysisQuote .instrument-price');assert p.locator('#analysisStatus').get_attribute('data-job-id')==first
   p.locator('[data-tab="fundamental"]').click();p.locator('input[name="valuationMode"][value="year"]').check();p.reload(wait_until='networkidle');p.wait_for_selector('#valuationGroup');assert p.locator('[data-tab="fundamental"]').get_attribute('aria-selected')=='true';assert p.locator('input[name="valuationMode"][value="year"]').is_checked();assert len(calls)==2;results['cases']['f5_cached_tab_and_year']={'job':first,'service_calls':len(calls)}
   p.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'));window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}));");p.wait_for_timeout(250);assert p.locator('#analysisStatus').get_attribute('data-job-id')==first;assert len(calls)==2;results['cases']['bfcache_pageshow_reconnect_without_source']=True
   p2=ctx.new_page();p2.goto(base+'/analysis/HPG',wait_until='networkidle');p2.wait_for_selector('#analysisQuote .instrument-price');assert p2.locator('#analysisStatus').get_attribute('data-job-id')==first;assert len(calls)==2
   p.bring_to_front();full_gates['HPG'].clear();p.locator('#refreshAnalysis').click();p.wait_for_function('old=>document.querySelector("#analysisStatus").dataset.jobId!==old',arg=first);second=state('HPG')['job']['id'];assert second!=first
   add_watchlist('ACB');p.goto(base+'/watchlist',wait_until='networkidle');p.locator('#watchBody a[href="/analysis/ACB"]').click();p.wait_for_url('**/analysis/ACB*');p.wait_for_function('()=>Boolean(document.querySelector("#analysisStatus").dataset.jobId)');acb=state('ACB')['job']['id'];assert state('ACB')['job']['state']=='queued';assert 'ACB' in p.locator('h1').inner_text()
   p2.reload(wait_until='networkidle');p2.wait_for_function('id=>document.querySelector("#analysisStatus").dataset.jobId===id',arg=second)
   full_gates['HPG'].set();wait('HPG');assert 'ACB' in p.locator('h1').inner_text();full_gates['ACB'].set();wait('ACB');p.wait_for_selector('#analysisQuote .instrument-price');results['cases']['two_tabs_and_hpg_acb']={'HPG':second,'ACB':acb,'max_parallel_full_services':peak};assert peak==1
   p.bring_to_front();p.locator('[data-tab="fundamental"]').click();p.wait_for_selector('#valuationGroup');p.locator('input[name="valuationMode"][value="year"]').check();before=p.locator('.valuation-values').inner_text();fail_next.add('ACB');p.locator('#refreshAnalysis').click();wait('ACB','partial');p.wait_for_function('()=>document.querySelector("#analysisStatus").textContent.includes("chưa đầy đủ")');assert p.locator('.valuation-values').inner_text()==before;assert 'Giữ kết quả tài chính thành công trước đó' in p.locator('.job-finance-status').inner_text();assert p.locator('#analysisQuote .instrument-price').is_visible();p.screenshot(path=str(OUT/'qa-failed-refresh-preserves-good.png'),full_page=True);results['cases']['financial_503_preserves_chart_and_good_finance']={'annual_values':before,'state':state('ACB')['job']['state']}
   p.get_by_role('button',name='Thử lại phân tích',exact=True).click();wait('ACB');p.wait_for_function('()=>document.querySelector("#analysisStatus").textContent.includes("Đã khôi phục")');results['cases']['retry_completed']=True
   before_calls=len(calls);p.goto(base+'/watchlist',wait_until='networkidle');p.locator('a[href="/analysis"]').first.click();p.wait_for_url('**/analysis/ACB*');p.wait_for_selector('#analysisQuote .instrument-price');p.locator('.analysis-recent-link').filter(has_text='HPG').first.click();p.wait_for_url('**/analysis/HPG*');p.wait_for_selector('#analysisQuote .instrument-price');assert p.locator('[data-tab="fundamental"]').get_attribute('aria-selected')=='true';assert len(calls)==before_calls;results['cases']['recent_and_sidebar_no_service_calls']=True
   p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(250);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');p.screenshot(path=str(OUT/'qa-mobile.png'),full_page=True);p2.close();b.close()
 finally:
  tech_gate.set()
  for gate in full_gates.values():gate.set()
  stop_workers();server.shutdown()
assert not errors,errors
results.update(service_calls=calls,max_parallel_full_services=peak,network=network,js_errors=errors);(OUT/'qa-ui.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8');print('PASS durable registration, leave before price, cached F5/tab/year, two tabs, queued ACB, 503 cache retention, retry, recent/sidebar, mobile; replay only')
