import os,sys,json,copy,time,threading,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT));OUT=Path(__file__).resolve().parents[1]
from dotenv import load_dotenv
load_dotenv(ROOT/'.env');os.environ.update(STOCK_ANALYZE_DB=str(OUT/'qa.sqlite'),NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='false')
with sqlite3.connect(ROOT/'data/stock_analyze.db') as src,sqlite3.connect(OUT/'qa.sqlite') as dest:src.backup(dest)
import requests
recent=json.loads((OUT/'api/recent-live.json').read_text(encoding='utf-8'))['data'];h=next(x for x in recent if x['symbol']=='HPG');hstate=requests.get('http://127.0.0.1:5000/api/analysis-jobs/'+h['id'],timeout=30).json();(OUT/'api/hpg-state-live.json').write_text(json.dumps(hstate,ensure_ascii=False,indent=2),encoding='utf-8');full=hstate['result'];gate=threading.Event();calls=[]
def record(step,symbol):
 calls.append({'step':step,'symbol':symbol,'at':time.time()});(OUT/'api/qa-worker-calls.json').write_text(json.dumps(calls,indent=2),encoding='utf-8')
import services.symbol_validation_service as validation
import services.analysis_service as service
import services.analysis_snapshot_service as snapshots
validation.validate_analysis_symbol=lambda symbol:{'valid':True,'symbol':symbol,'is_bank':False}
def technical(symbol,chart_days=90):record('technical',symbol);return copy.deepcopy(full['technical']),copy.deepcopy(full['chart'])
def finance(symbol,**kw):
 record('financial-start',symbol);gate.wait(90);record('financial-finish',symbol);return copy.deepcopy(full)
service.build_technical_bundle=technical;service.get_analysis_bundle=finance;snapshots.persist_analysis_bundle=lambda *a,**kw:{'saved':True,'kind':'QA no external persistence'}
from app import create_app
app=create_app()
@app.post('/qa/release-finance')
def release():gate.set();return {'success':True}
app.run(host='127.0.0.1',port=5012,use_reloader=False,threaded=True)
