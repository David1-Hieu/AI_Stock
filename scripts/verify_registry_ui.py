import sys,json,tempfile,os,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_valuation_registry_restart import RegistryRestartTests
from test_quarterly_valuation import QuarterlyValuationTests
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
out=ROOT/'docs/verification/registry-restart';out.mkdir(exist_ok=True)
h=RegistryRestartTests('test_persistent_hpg_flask_endpoint');h.test_persistent_hpg_flask_endpoint()
p=QuarterlyValuationTests('test_endpoint_replay_preserves_scoring_and_annual_contract');p.test_endpoint_replay_preserves_scoring_and_annual_contract()
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900})
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   for symbol,bundle,expected in [('PVD',p.payload,['16,61','0,87','975']),('HPG',h.payload,['6,29','1,16','3.251'])]:
    (out/(symbol+'-endpoint-replay.json')).write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf8')
    page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route,_request=None,b=bundle:route.fulfill(json=b))
    page.goto(f'http://127.0.0.1:{server.server_port}/analysis/'+symbol,wait_until='networkidle');page.locator('[data-tab="fundamental"]').click()
    assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==expected
    assert 'Bổ sung từ BCTC đã đối chiếu' in page.locator('#valuationGroup').inner_text()
    page.locator('#valuationGroup').screenshot(path=str(out/(symbol+'-quarter.png')))
    page.locator('input[value="year"][name="valuationMode"]').check();assert 'Ngày giá FHSC chưa xác minh' in page.locator('#valuationGroup').inner_text();page.locator('#valuationGroup').screenshot(path=str(out/(symbol+'-year.png')))
   browser.close();print('PASS persistent registry -> Flask JSON -> UI; PVD/HPG quarter/year. Price and annual payload replay.')
 finally:server.shutdown()
