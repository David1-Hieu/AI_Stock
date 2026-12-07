"""Compute the Flask endpoint with recorded gateway frames, then replay in Edge."""
import sys,json,tempfile,os,threading,copy
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_quarterly_valuation import QuarterlyValuationTests
case=QuarterlyValuationTests('test_endpoint_replay_preserves_scoring_and_annual_contract');case.test_endpoint_replay_preserves_scoring_and_annual_contract();bundle=case.payload
from test_valuation_statement_inputs import SourceInputsTests
hpg_case=SourceInputsTests('test_hpg_endpoint_recorded_summary_and_incomplete_source');hpg_case.test_hpg_endpoint_recorded_summary_and_incomplete_source();hpg_bundle=hpg_case.payload
OUT=ROOT/'docs/verification/computed-quarterly-valuation';OUT.mkdir(parents=True,exist_ok=True);(OUT/'endpoint-replay-PVD.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8')
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/ui.db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});calls=[];errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:calls.append(r.url) if '/api/analysis-data/' in r.url else None)
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   def response(route):
    if '/PVD?' in route.request.url:route.fulfill(json=bundle)
    else:
     route.fulfill(json=hpg_bundle)
   page.route('**/api/analysis-data/**',response)
   base=f'http://127.0.0.1:{server.server_port}';page.goto(base+'/analysis/PVD',wait_until='networkidle');page.locator('[data-tab="fundamental"]').click()
   page.wait_for_function("document.querySelector('#valuationPeriod')?.value==='2026-Q3'")
   def values():return page.locator('.valuation-values .data-cell strong').all_inner_texts()
   assert values()==['16,61','0,87','975'],values();text=page.locator('#valuationGroup').inner_text();assert 'EPS TTM ước tính' in text;assert '2025-Q4 – 2026-Q3' in text;assert 'LNST công ty mẹ 4 quý / cổ phiếu lưu hành cuối kỳ' in text;assert 'FHSC' in text;assert '20/11/2026' in text;assert '16.200' in text;assert 'P/E TTM ước tính' in text;assert '18.526,041' in text
   page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-quarter-1440.png'));count=len(calls)
   page.locator('#valuationPeriod').select_option('2026-Q2');assert values()==['N/A','N/A','N/A'];assert '2025-Q3 – 2026-Q2' in page.locator('.ttm-provenance').inner_text();assert '975' not in page.locator('.valuation-values').inner_text();page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-quarter-missing-inputs.png'))
   page.locator('input[name="valuationMode"][value="year"]').check();assert values()==['15,17','0,94','1.868'];assert page.locator('.valuation-values .data-cell span').last.inner_text()=='EPS';assert page.locator('.ttm-provenance').count()==0;page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-year-2025.png'))
   page.locator('input[name="valuationMode"][value="quarter"]').check();page.locator('#valuationPeriod').select_option('2026-Q3');assert len(calls)==count;page.set_viewport_size({'width':390,'height':900});assert page.locator('#valuationGroup').evaluate('(e)=>e.getBoundingClientRect().right<=innerWidth+1');page.locator('#valuationGroup').screenshot(path=str(OUT/'pvd-quarter-390.png'))
   page.locator('#analysisSymbolInput').fill('HPG');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/HPG');page.locator('[data-tab="fundamental"]').click();page.wait_for_selector('#valuationGroup');assert values()==['N/A','N/A','N/A'];assert '975' not in page.locator('#valuationGroup').inner_text();assert 'PV Drilling' not in page.locator('#valuationGroup').inner_text();assert 'BS_ORDINARY_SHARES_OUTSTANDING' in page.locator('#valuationGroup').inner_text();page.locator('#valuationGroup').screenshot(path=str(OUT/'hpg-missing-source.png'))
   page.locator('#analysisSymbolInput').fill('PVD');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/PVD');page.locator('[data-tab="fundamental"]').click();page.wait_for_function("document.querySelector('.valuation-values')?.textContent.includes('975')");assert values()==['16,61','0,87','975'];assert not errors,errors
   from services.quarterly_display_valuation import calculate_quarterly_valuation
   from services.valuation_ttm_display import evidence_records
   for missing,expected in [('profit_inputs',['N/A','0,87','N/A']),('equity',['16,61','N/A','975'])]:
    records=copy.deepcopy(evidence_records());records[0].pop(missing)
    display=calculate_quarterly_valuation('PVD','2026-Q3','2026-Q3',bundle['technical'],bundle['chart'],records)
    partial=copy.deepcopy(bundle);row=partial['fundamental']['quarterly_valuation_ratios'][0];row['display_valuation']=display;row['eps_ttm']=display['eps_ttm']
    page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route,_request=None,payload=partial:route.fulfill(json=payload))
    page.reload(wait_until='networkidle');page.locator('[data-tab="fundamental"]').click();assert values()==expected,values()
    page.locator('#valuationGroup').screenshot(path=str(OUT/f'missing-{missing}.png'))
   from test_valuation_source_status import SourceStatusTests
   official=SourceStatusTests('test_official_hpg_fixture_endpoint_not_live_api');official.test_official_hpg_fixture_endpoint_not_live_api()
   official_bundle=official.payload
   proof=ROOT/'docs/verification/hpg-independent'
   (proof/'endpoint-official-pdf-replay-HPG.json').write_text(json.dumps(official_bundle,ensure_ascii=False,indent=2),encoding='utf8')
   page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route:route.fulfill(json=official_bundle))
   page.set_viewport_size({'width':1440,'height':900});page.goto(base+'/analysis/HPG',wait_until='networkidle');page.locator('[data-tab="fundamental"]').click()
   assert values()==['6,29','1,16','3.251'],values()
   assert 'EPS TTM ước tính' in page.locator('#valuationGroup').inner_text()
   page.locator('#valuationGroup').screenshot(path=str(proof/'hpg-official-pdf-replay.png'))
   n=len(calls);page.locator('input[name="valuationMode"][value="year"]').check();assert 'Ngày giá FHSC chưa xác minh' in page.locator('#valuationGroup').inner_text()
   page.locator('input[name="valuationMode"][value="quarter"]').check();assert values()==['6,29','1,16','3.251'];assert len(calls)==n
   from services.valuation_statement_inputs import ValuationInputRecords
   failures={'income':{'status':'source_error','table':'income','http_status':503},'balance':{'status':'source_error','table':'balance','http_status':503}}
   failed=copy.deepcopy(official_bundle);failed['fundamental']['quarterly_valuation_status']=failures
   failed['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']=calculate_quarterly_valuation('HPG','2026-Q3','2026-Q3',official_bundle['technical'],[],ValuationInputRecords([],failures))
   page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route:route.fulfill(json=failed));page.reload(wait_until='networkidle');page.locator('[data-tab="fundamental"]').click()
   assert values()==['N/A','N/A','N/A'];assert 'HTTP 503' in page.locator('#valuationGroup').inner_text();assert 'Chưa thể xác định nguồn thiếu trường' in page.locator('#valuationGroup').inner_text()
   page.locator('#valuationGroup').screenshot(path=str(proof/'hpg-source-503.png'))
   page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route:route.fulfill(json=bundle));page.goto(base+'/analysis/PVD',wait_until='networkidle');page.locator('[data-tab="fundamental"]').click();assert values()==['16,61','0,87','975'];assert not errors,errors
   live_path=proof/'endpoint-live-HPG.json'
   if live_path.exists():
    live=json.loads(live_path.read_text(encoding='utf8'));assert live['status']==200
    page.unroute('**/api/analysis-data/**');page.route('**/api/analysis-data/**',lambda route:route.fulfill(json=live['payload']))
    page.goto(base+'/analysis/HPG',wait_until='networkidle');page.locator('[data-tab="fundamental"]').click();assert values()==['N/A','N/A','N/A']
    assert 'BS_ORDINARY_SHARES_OUTSTANDING' in page.locator('#valuationGroup').inner_text()
    page.locator('#valuationGroup').screenshot(path=str(proof/'hpg-live-response-quarter.png'))
    page.locator('input[name="valuationMode"][value="year"]').check()
    assert 'Ngày giá FHSC chưa xác minh' in page.locator('#valuationGroup').inner_text()
    page.locator('#valuationGroup').screenshot(path=str(proof/'hpg-live-response-year.png'))
    (proof/'live-ui-values.json').write_text(json.dumps({'mode':'UI renders captured live endpoint response, no second live fetch','quarter':['N/A','N/A','N/A'],'year':values(),'period':page.locator('#valuationPeriod').input_value()},ensure_ascii=False,indent=2),encoding='utf8')
   browser.close();print('PASS endpoint + computed PVD quarter/year, historical window, independent missing inputs, HPG/PVD navigation, mobile group, selector no requests')
 finally:server.shutdown()
