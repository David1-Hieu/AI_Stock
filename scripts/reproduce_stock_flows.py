"""Browser reproduction using this interpreter's Flask and real stock APIs."""
import sys,os,json,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from werkzeug.serving import make_server
from app import create_app
from playwright.sync_api import sync_playwright
out=ROOT/'docs/verification/stock-flow-repair';out.mkdir(parents=True,exist_ok=True)
phase=os.getenv('STOCK_REPRO_PHASE','before')
server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
responses=[];errors=[];requests=[]
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900})
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.on('request',lambda r:requests.append({'url':r.url,'method':r.method,'body':r.post_data}) if '/api/screener/' in r.url or '/api/analysis-data/' in r.url else None)
  def response(r):
   if '/api/screener/' in r.url or '/api/analysis-data/' in r.url:
    try:body=r.json()
    except Exception:body={'not_json':True}
    responses.append({'url':r.url,'status':r.status,'body':body})
  page.on('response',response)
  base=os.getenv('STOCK_REPRO_BASE',f'http://127.0.0.1:{server.server_port}')
  page.goto(base+'/screener',wait_until='networkidle');page.locator('#newScreeningSet').click();page.locator('#screenerSymbolInput').fill('ACB,HPG,PVD')
  page.locator('.screener-options summary').click();page.locator('.screener-refresh-option').click()
  with page.expect_response('**/api/screener/run',timeout=600000):page.locator('#runScreening').click()
  page.wait_for_function("!document.querySelector('#runScreening').disabled")
  page.screenshot(path=str(out/(phase+'-screener.png')),full_page=True)
  page.goto(base+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill('HPG');page.locator('#analysisSymbolForm button').click()
  page.wait_for_timeout(1500)
  # The before case is expected to fail quickly at symbol validation. After
  # case waits for the real full financial response when it is dispatched.
  if phase!='before':
   deadline=time.time()+600
   while time.time()<deadline and not any('/HPG?' in r['url'] and ('scope=technical' not in r['url'] or (r['status']>=400 and r['status'] not in [502,504])) for r in responses):page.wait_for_timeout(500)
  else:page.wait_for_timeout(3500)
  page.screenshot(path=str(out/(phase+'-analysis.png')),full_page=True)
  (out/(phase+'-network.json')).write_text(json.dumps({'interpreter':sys.executable,'requests':requests,'responses':responses,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf8')
  print(json.dumps({'phase':phase,'responses':[(r['url'].split('/api/')[-1],r['status'],r['body'].get('error'),r['body'].get('reason')) for r in responses],'js_errors':errors},ensure_ascii=False),flush=True)
  browser.close()
finally:server.shutdown()
