"""Legacy stock APIs + Screener UI regression with captured HPG data, QA output only."""
import copy,json,os,sys,tempfile,threading
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));OUT=ROOT/'docs/verification/analysis-resume'
fixture=json.loads((OUT/'HPG-first-result.json').read_text(encoding='utf8'))['result'];errors=[];network=[]
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(tmp)/'qa.sqlite'),'NEWS_SCHEDULER_ENABLED':'false','AI_STOCK_MANAGED_RUN':'0'}):
 from app import create_app
 import services.screener_service as screener
 from batch_collect import make_stock_row
 from werkzeug.serving import make_server
 from playwright.sync_api import sync_playwright
 def collect(symbol,**kwargs):return make_stock_row(symbol,copy.deepcopy(fixture['technical']),copy.deepcopy(fixture['fundamental']))
 with patch.object(screener,'BATCH_RESULTS_DIR',Path(tmp)),patch.object(screener,'CACHE_DIR',Path(tmp)/'cache'),patch.object(screener,'WEB_RESULT_PATH',Path(tmp)/'screener.json'),patch.object(screener,'collect_one_symbol',side_effect=collect),patch.object(screener,'_enrich_relative_strength',return_value={'version':'QA replay','benchmark':'VNINDEX','coverage_count':0,'errors':[]}),patch('services.analysis_service.get_analysis_bundle',return_value=copy.deepcopy(fixture)),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG','is_bank':False}),patch('services.analysis_snapshot_service.persist_analysis_bundle',return_value={'saved':True}):
  app=create_app();client=app.test_client();legacy=client.get('/api/analysis-data/HPG?chart_days=90');assert legacy.status_code==200;assert legacy.json['scoring']['final_score']==fixture['scoring']['final_score']
  server=make_server('127.0.0.1',0,app,threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.on('pageerror',lambda e:errors.append(str(e)))
    def response(r):
     if '/api/screener/' in r.url:
      try:network.append({'url':r.url,'status':r.status,'body':r.json()})
      except Exception:pass
    p.on('response',response);p.goto(base+'/screener',wait_until='networkidle');p.locator('#screenerSymbolInput').fill('HPG');p.locator('#screenerSymbolInput').press('Enter');p.locator('#runScreening').click();p.wait_for_selector('a[href="/analysis/HPG"]',timeout=20000);p.wait_for_timeout(200)
    result=next(x['body'] for x in network if x['url'].endswith('/api/screener/run'));assert result['data'][0]['fundamental_score']==77;assert result['data'][0]['final_score']==65.12;p.screenshot(path=str(OUT/'regression-screener-replay.png'),full_page=True);b.close()
  finally:server.shutdown()
assert not errors,errors
(OUT/'legacy-screener-regression.json').write_text(json.dumps({'mode':'captured HPG replay; real API route/ranking/scorer/UI, collect and RS source mocked; isolated output; no new FHSC','legacy_full_status':legacy.status_code,'legacy_full_score':legacy.json['scoring']['final_score'],'network':network,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf8');print('PASS legacy full API and Screener UI/scoring: HPG final65.12 fundamental77; replay, no live FHSC')
