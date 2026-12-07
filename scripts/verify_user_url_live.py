"""Browser-only live verification of the user's exact origin. No API replay."""
import os,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'docs/verification/user-url';out.mkdir(parents=True,exist_ok=True)
phase=os.getenv('USER_URL_PHASE','before');base='http://127.0.0.1:5000';symbols=os.getenv('USER_URL_SYMBOLS','HPG')
network=[];console=[];errors=[];ui={}
def save():
 (out/(phase+'-network.json')).write_text(json.dumps({'base':base,'symbols':symbols,'mode':'live browser, no route mocking','network':network,'console_errors':console,'js_errors':errors,'ui':ui},ensure_ascii=False,indent=2),encoding='utf8')
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900})
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('console',lambda m:console.append(m.text) if m.type=='error' else None)
 def request(r):
  if '/api/screener/' in r.url or '/api/analysis-data/' in r.url:network.append({'event':'request','url':r.url,'method':r.method,'body':r.post_data,'at':time.time()});save()
 def response(r):
  if '/api/screener/' in r.url or '/api/analysis-data/' in r.url:
   try:body=r.json()
   except Exception:body={'not_json':True}
   network.append({'event':'response','url':r.url,'status':r.status,'body':body,'request_id':r.headers.get('x-request-id'),'at':time.time()});save()
 page.on('request',request);page.on('response',response)
 try:
  page.goto(base+'/screener',wait_until='networkidle');page.locator('#newScreeningSet').click();page.locator('#screenerSymbolInput').fill(symbols)
  page.locator('.screener-options summary').click();page.locator('.screener-refresh-option').click()
  with page.expect_response('**/api/screener/run',timeout=600000):page.locator('#runScreening').click()
  page.wait_for_function("!document.querySelector('#runScreening').disabled")
  ui['screener']={'meta':page.locator('#screeningMeta').inner_text(),'table':page.locator('#screeningBody').inner_text(),'run_disabled':page.locator('#runScreening').is_disabled()}
  page.screenshot(path=str(out/(phase+'-screener.png')),full_page=True)
  page.goto(base+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill('HPG');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/HPG')
  deadline=time.time()+600
  while time.time()<deadline:
   replies=[x for x in network if x['event']=='response' and '/api/analysis-data/HPG?' in x['url']]
   if any('scope=technical' not in x['url'] for x in replies):break
   if any(x['status']>=400 and x['status'] not in [502,504] for x in replies):break
   page.wait_for_timeout(300)
  page.wait_for_timeout(500)
  ui['analysis']={'status':page.locator('#analysisStatus').inner_text(),'chart_count':page.locator('.ohlcv-chart').count(),'refresh_disabled':page.locator('#refreshAnalysis').is_disabled(),'quote':page.locator('#analysisQuote').inner_text()}
  if os.getenv('USER_URL_RETRY')=='1':
   before=len(network)
   with page.expect_response('**/api/analysis-data/HPG?chart_days=90&scope=technical',timeout=600000):page.locator('#refreshAnalysis').click()
   page.wait_for_timeout(500)
   ui['retry_requests']=[x['url'] for x in network[before:] if x['event']=='request']
   ui['retry_status']=page.locator('#analysisStatus').inner_text()
  page.screenshot(path=str(out/(phase+'-analysis.png')),full_page=True)
  if page.locator('[data-tab="fundamental"]').count() and page.locator('.analysis-main-panel').is_visible():
   page.locator('[data-tab="fundamental"]').click();page.screenshot(path=str(out/(phase+'-financial.png')),full_page=True)
   if page.locator('input[name="valuationMode"][value="year"]').count():
    page.locator('input[name="valuationMode"][value="year"]').check();page.screenshot(path=str(out/(phase+'-year.png')),full_page=True)
  save();print(json.dumps({'responses':[(x['url'],x['status'],x['body'].get('reason'),x['body'].get('data_status')) for x in network if x['event']=='response'],'js_errors':errors,'ui':ui},ensure_ascii=False),flush=True)
 finally:save();browser.close()
