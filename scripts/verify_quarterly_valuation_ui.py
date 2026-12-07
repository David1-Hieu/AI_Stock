"""Browser verification of the real endpoint replay saved by the audit."""
import json,os,tempfile,threading,sys,copy
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));OUT=ROOT/'docs/verification/pvd-quarterly'
bundle=json.loads((OUT/'endpoint-replay.json').read_text(encoding='utf-8'))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/ui.db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});calls=[];errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:calls.append(r.url) if '/api/analysis-data' in r.url else None)
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   page.route('**/api/analysis-data/**',lambda r:r.fulfill(json=bundle))
   page.goto(f'http://127.0.0.1:{server.server_port}/analysis/PVD',wait_until='networkidle');page.locator('[data-tab="fundamental"]').click()
   page.wait_for_function("document.querySelector('#valuationPeriod')?.value==='2026-Q3'")
   def values():return page.locator('.valuation-values .data-cell strong').all_inner_texts()
   assert values()==['N/A','1,00','N/A'],values();page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-quarter-1440.png'))
   count=len(calls);page.locator('input[name="valuationMode"][value="year"]').check();assert values()==['15,17','0,94','1.868'],values();assert page.locator('#valuationPeriod').input_value()=='2025';page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-year-1440.png'))
   page.locator('input[name="valuationMode"][value="quarter"]').check();page.locator('#valuationPeriod').select_option('2026-Q2');assert '2026-Q2' in page.locator('.ratio-provenance').inner_text();page.locator('#valuationPeriod').select_option('2026-Q3');assert len(calls)==count
   page.set_viewport_size({'width':390,'height':900});page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-quarter-390.png'));assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
   missing=copy.deepcopy(bundle);missing['fundamental']['quarterly_valuation_ratios']=[];page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda r:r.fulfill(json=missing));page.reload(wait_until='networkidle');page.locator('[data-tab="fundamental"]').click();assert values()==['N/A','N/A','N/A'];assert 'Chưa có bản ghi' in page.locator('#valuationGroup').inner_text();page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-missing-quarter.png'))
   page.locator('input[name="valuationMode"][value="year"]').check();assert values()==['15,17','0,94','1.868'];assert not errors,errors
   browser.close();print('PASS: Q3/2026, annual2025, quarter selection, no selector requests, missing quarter, mobile')
 finally:server.shutdown()
