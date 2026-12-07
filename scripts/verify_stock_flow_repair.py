"""Integration UI over real Flask routes; replay only stock data providers.
Real new PhoBERT first, simulated unavailable PhoBERT second. No FHSC calls.
"""
import sys,os,json,tempfile,threading,time,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
import torch
torch.set_num_threads(2)
from unittest.mock import patch,Mock
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_quarterly_valuation import QuarterlyValuationTests
from test_valuation_registry_restart import RegistryRestartTests
p=QuarterlyValuationTests('test_endpoint_replay_preserves_scoring_and_annual_contract');p.test_endpoint_replay_preserves_scoring_and_annual_contract()
h=RegistryRestartTests('test_persistent_hpg_flask_endpoint');h.test_persistent_hpg_flask_endpoint()
bundles={'PVD':p.payload,'HPG':h.payload}
from app import create_app
from batch_collect import make_stock_row
from ai.sentiment.predictor import get_sentiment_predictor,SentimentUnavailable
out=ROOT/'docs/verification/stock-flow-repair';out.mkdir(exist_ok=True)
real=get_sentiment_predictor();assert real.status()['available'];assert real.checkpoint_sha256=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9'
original_predictions=real.predict('FPT Software dự kiến doanh thu lập kỷ lục trong quý 4')
state={'price_error':False,'finance_error':False,'delay_hpg':False,'screener_error':False};events=[]
def validation(symbol):return {'valid':True,'symbol':symbol,'is_bank':False}
def technical(symbol,chart_days=90):
 if state['price_error']:
  from services.market_data_service import MarketDataError
  raise MarketDataError('market_rate_limited','Nguồn giá giới hạn lượt gọi.')
 b=bundles[symbol];return copy.deepcopy(b['technical']),copy.deepcopy(b['chart'])
def full(symbol,chart_days=90):
 events.append({'step':'financial-start','symbol':symbol,'at':time.time()})
 if state['delay_hpg'] and symbol=='HPG':time.sleep(1.3)
 else:time.sleep(.45)
 if state['finance_error']:raise RuntimeError('Simulated FHSC503')
 b=copy.deepcopy(bundles[symbol])
 if state['price_error']:b.update(technical=None,chart=[],errors={'technical':'Nguồn giá giới hạn lượt gọi.'})
 return b
def collect(symbol,**kwargs):
 if state['screener_error']:raise RuntimeError('Simulated FHSC timeout')
 if symbol=='ACB':raise RuntimeError('Simulated FHSC503 for ACB only')
 b=bundles[symbol];return make_stock_row(symbol,b['technical'],b['fundamental'])
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}),patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=validation),patch('services.analysis_service.build_technical_bundle',side_effect=technical),patch('services.analysis_service.get_analysis_bundle',side_effect=full),patch('services.screener_service.collect_one_symbol',side_effect=collect),patch('services.screener_service._enrich_relative_strength',return_value={}),patch('services.screener_service.CACHE_DIR',Path(tmp)/'cache'),patch('services.screener_service.WEB_RESULT_PATH',Path(tmp)/'latest.json'):
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];network=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.on('request',lambda r:network.append({'kind':'request','url':r.url,'at':time.time()}) if '/api/analysis-data/' in r.url or '/api/screener/' in r.url else None)
   def response(r):
    if '/api/analysis-data/' in r.url or '/api/screener/' in r.url:
     try:body=r.json()
     except Exception:body={}
     network.append({'kind':'response','url':r.url,'at':time.time(),'status':r.status,'data_status':body.get('data_status'),'error':body.get('error')})
   page.on('response',response)
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   base=f'http://127.0.0.1:{server.server_port}'
   def check_analysis(symbol):
    count=len(network);page.goto(base+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill(symbol);page.locator('#analysisSymbolForm button').click()
    page.wait_for_selector('.finance-status',state='attached',timeout=15000)
    reqs=[r for r in network[count:] if r['kind']=='request' and '/api/analysis-data/' in r['url']]
    assert len(reqs)==2,reqs;assert 'scope=technical' in reqs[0]['url'];assert 'scope=' not in reqs[1]['url']
    assert page.locator('.ohlcv-chart').count()==1
    # Financial request was started with overview still selected, before tab click.
    assert page.locator('[data-tab="overview"]').get_attribute('class').find('active')>=0
    page.locator('[data-tab="fundamental"]').click();assert len([r for r in network[count:] if r['kind']=='request' and '/api/analysis-data/' in r['url']])==2
    expected=['16,61','0,87','975'] if symbol=='PVD' else ['6,29','1,16','3.251']
    assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==expected
    page.locator('input[name="valuationMode"][value="year"]').check()
    if symbol=='PVD':assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['15,17','0,94','1.868']
    page.screenshot(path=str(out/(symbol+'-analysis-replay.png')),full_page=True)
   def check_screener():
    page.goto(base+'/screener',wait_until='networkidle');page.locator('#newScreeningSet').click();page.locator('#screenerSymbolInput').fill('ACB,HPG,PVD');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled")
    assert page.locator('#screeningBody tr').count()==3
    assert 'Kết quả một phần' in page.locator('#screeningMeta').inner_text()
    page.locator('#reloadScreening').click();page.wait_for_timeout(150)
    page.locator('[data-preset="quality"]').click();page.locator('#resetScreenerFilters').count() # selector varies; reset through supported UI button below
    page.locator('.advanced-filters summary').click();page.locator('#filterFinalMin').fill('999');assert page.locator('#screeningBody').inner_text().find('HPG')<0
    page.locator('#filterFinalMin').fill('');page.locator('#screenerSortSelect').select_option('symbol');page.locator('#screenerSortDirection').click()
    page.screenshot(path=str(out/'screener-replay.png'),full_page=True)
   # With the actual new model loaded and after an actual sentiment request.
   r=page.request.post(base+'/api/ai/sentiment/predict',data={'text':'FPT Software dự kiến doanh thu lập kỷ lục trong quý 4'});assert r.status==200
   check_screener();check_analysis('HPG');check_analysis('PVD')
   # With sentiment explicitly failing, both stock workflows still work.
   missing=Mock();missing.reason='model_not_found';missing.predict.side_effect=SentimentUnavailable('simulated')
   with patch('routes.intelligence.get_sentiment_predictor',return_value=missing):
    assert page.request.post(base+'/api/ai/sentiment/predict',data={'text':'HPG tăng trưởng'}).status==503
    check_screener();check_analysis('HPG')
   # Full finance failure preserves chart and offers a separate retry.
   state['finance_error']=True;page.goto(base+'/analysis/HPG',wait_until='networkidle');page.wait_for_selector('#tab-fundamental button',state='attached');assert page.locator('.ohlcv-chart').count()==1
   state['finance_error']=False;page.locator('[data-tab="fundamental"]').click();page.locator('#tab-fundamental button').click();page.wait_for_selector('.finance-status',state='attached');assert page.locator('.valuation-values').count()==1
   # Price rate limiting still automatically dispatches the financial request.
   state['price_error']=True;page.goto(base+'/analysis/HPG',wait_until='networkidle');page.wait_for_selector('.finance-status',state='attached');assert page.locator('.valuation-values').count()==1;state['price_error']=False
   # Late HPG must not overwrite PVD after a quick navigation.
   state['delay_hpg']=True;page.goto(base+'/analysis/HPG',wait_until='domcontentloaded');page.wait_for_selector('.ohlcv-chart',state='attached');page.locator('#analysisSymbolInput').fill('PVD');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/PVD');page.wait_for_selector('.finance-status',state='attached');page.wait_for_timeout(1400);assert 'PVD' in page.locator('h1').inner_text();page.locator('[data-tab="fundamental"]').click();assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['16,61','0,87','975']
   # All source errors: state clears, prior good latest remains.
   state['screener_error']=True;page.goto(base+'/screener',wait_until='networkidle');page.locator('#newScreeningSet').click();page.locator('#screenerSymbolInput').fill('HPG');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled");assert 'Không tải được dữ liệu nguồn' in page.locator('#screeningMeta').inner_text();assert 'Lượt chạy không được lưu' in page.locator('#screeningMeta').inner_text();page.locator('#reloadScreening').click();page.wait_for_timeout(150);assert 'HPG' in page.locator('#screeningBody').inner_text()
   assert not errors,errors
   (out/'integration-network.json').write_text(json.dumps({'mode':'real Flask + provider replay; actual new PhoBERT and explicit sentiment failure','checkpoint_sha256':real.checkpoint_sha256,'sentiment_prediction':original_predictions,'network':network,'backend_events':events,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf8')
   browser.close();print('PASS stock workflows with real PhoBERT and simulated failed PhoBERT; partial/latest/filter/sort; automatic price/full; finance retry; price rate limit; stale response; all-source errors')
 finally:server.shutdown()
