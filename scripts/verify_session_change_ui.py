"""Controlled quote/race regression using the real FHSC JSON captured on local Flask."""
import copy,json,os,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
from services.session_price_change import session_price_change
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
OUT=ROOT/'docs/verification/session-change'
data=json.loads((OUT/'after-browser.json').read_text(encoding='utf8'))
bundles={r['body']['symbol']:r['body'] for r in data['network'] if r['phase']=='full' and r['status']==200}
assert all(s in bundles for s in ['ACB','FPT','PVD'])
state={'case':None,'delay_acb':False};network=[];errors=[];results={}
def make(symbol):
 b=copy.deepcopy(bundles[symbol]);t=b['technical'];chart=b['chart']
 if state['case']:
  if state['case']=='red_candle':chart[-1].update(open=20,high=20.5,low=19,close=19.6);chart[-2]['close']=19.55
  elif state['case']=='flat':chart[-1]['close']=chart[-2]['close']
  elif state['case']=='down':chart[-1]['close']=chart[-2]['close']-.1
  elif state['case']=='missing':chart=chart[-1:]
  t['last_price']=chart[-1]['close'];t['last_date']=chart[-1]['date'];t['session_change']=session_price_change(pd.DataFrame(chart),symbol=symbol,price_unit=t['price_unit'],latest_date=t['last_date'],source='QA replay of captured FHSC bars');b['chart']=chart
 return b

def technical(symbol,chart_days=90):
 b=make(symbol);return b['technical'],b['chart']
def full(symbol,chart_days=90):
 if state['delay_acb'] and symbol=='ACB':time.sleep(1.2)
 return make(symbol)
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/test.sqlite','NEWS_SCHEDULER_ENABLED':'false'}),patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=lambda s:{'valid':True,'symbol':s,'is_bank':s=='ACB'}),patch('services.analysis_service.build_technical_bundle',side_effect=technical),patch('services.analysis_service.get_analysis_bundle',side_effect=full):
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:network.append({'url':r.url,'at':time.time()}) if '/api/analysis-data/' in r.url else None)
   for case,direction in [('red_candle','up'),('flat','flat'),('down','down'),('missing',None)]:
    state['case']=case;page.goto(base+'/analysis/ACB',wait_until='networkidle');page.wait_for_selector('.finance-status',state='attached')
    change=page.locator('#analysisQuote .session-change');assert change.get_attribute('data-direction')==direction,(case,change.inner_text())
    quote=page.locator('#analysisQuote').inner_text();assert ('Chưa đủ dữ liệu' in quote)==(case=='missing')
    if case=='flat':assert '→ ĐI NGANG 0 đồng/cp (0,00%)' in quote and 'flat' in change.get_attribute('class'),quote
    if case=='down':assert '↓ GIẢM -100 đồng/cp (-0,51%)' in quote and 'bad' in change.get_attribute('class'),quote
    if case=='red_candle':
     assert 'TĂNG +50 đồng/cp (+0,26%)' in quote
     page.locator('[data-tab="technical"]').click();assert 'Xu hướng kỹ thuật: Giảm' in page.locator('#tab-technical .analysis-section-head').inner_text()
     fill=page.locator('.ohlcv-candle').last.locator('rect').get_attribute('fill');assert fill=='#fb7185',fill
    page.locator('.analysis-workbench-head').screenshot(path=str(OUT/f'qa-{case}-quote.png'));results[case]=quote
   state.update(case=None,delay_acb=True);page.goto(base+'/analysis/ACB',wait_until='domcontentloaded');page.wait_for_selector('.finance-loading',state='attached');page.locator('#analysisSymbolInput').fill('FPT');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/FPT');page.wait_for_selector('.finance-status',state='attached');page.wait_for_timeout(1400)
   quote=page.locator('#analysisQuote').inner_text();assert '46,30' in quote and 'TĂNG +1.700 đồng/cp (+3,81%)' in quote,quote;assert 'FPT' in page.locator('h1').inner_text();assert '19,55' not in quote
   page.locator('.analysis-workbench-head').screenshot(path=str(OUT/'qa-fast-ACB-to-FPT.png'));results['fast_switch']=quote
   page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(300);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('.analysis-workbench-head').screenshot(path=str(OUT/'qa-FPT-mobile.png'))
   assert not errors,errors
   (OUT/'qa-ui.json').write_text(json.dumps({'mode':'Real Flask and browser; replay of after-browser real FHSC JSON, controlled negative/zero/missing and delayed ACB response; no fresh FHSC calls','results':results,'network':network,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf8');browser.close()
 finally:server.shutdown()
print('PASS red candle with positive session change, bearish EMA separation, flat, down, missing, delayed ACB/FPT switch and mobile layout')
