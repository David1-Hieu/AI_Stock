import os,sys,threading,json,time,copy,requests
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
Q=ROOT/'outputs/ui-ux-v5/_qa';os.environ.update(STOCK_ANALYZE_DB=str(Q/'frozen.sqlite'),EOD_ENABLED='true',NEWS_SCHEDULER_ENABLED='false',AI_STOCK_MANAGED_RUN='0')
# QA renders the actual Flask routes against a snapshot. No provider fetch is needed to inspect saved UI.
external=[];orig=requests.sessions.Session.request
def local_only(self,method,url,*a,**kw):
 if urlparse(str(url)).hostname not in ('127.0.0.1','localhost','::1'):
  external.append({'method':method,'host':urlparse(str(url)).hostname});raise requests.ConnectionError('QA provider access disabled; saved data inspection')
 return orig(self,method,url,*a,**kw)
requests.sessions.Session.request=local_only
from app import create_app
from werkzeug.serving import make_server

from batch_collect import make_stock_row
import sqlite3
conn=sqlite3.connect(Q/'frozen.sqlite');bundles={}
for code in ['PVD','HPG','ACB']:
 row=conn.execute("SELECT result_json FROM analysis_jobs WHERE symbol=? AND state='complete' ORDER BY finished_at DESC LIMIT 1",(code,)).fetchone()
 if row:bundles[code]=json.loads(row[0])
conn.close();state={'delay':3,'error':False};events=[]
def valid(s):events.append({'step':'profile','symbol':s});return {'valid':True,'symbol':s,'is_bank':s=='ACB'}
def tech(s,**kw):events.append({'step':'price','symbol':s});time.sleep(.2);return copy.deepcopy(bundles[s]['technical']),copy.deepcopy(bundles[s]['chart'])
def full(s,**kw):
 events.append({'step':'finance','symbol':s});time.sleep(state['delay'])
 if state['error']:raise RuntimeError('QA controlled finance failure')
 return copy.deepcopy(bundles[s])
def collect(s,**kw):
 if s not in bundles:raise RuntimeError('QA controlled source unavailable')
 return make_stock_row(s,bundles[s]['technical'],bundles[s]['fundamental'])
patchers=[patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=valid),patch('services.analysis_service.build_technical_bundle',side_effect=tech),patch('services.analysis_service.get_analysis_bundle',side_effect=full),patch('services.screener_service.collect_one_symbol',side_effect=collect),patch('services.screener_service._enrich_relative_strength',return_value={}),patch('services.screener_service.CACHE_DIR',Q/'screener-cache'),patch('services.screener_service.WEB_RESULT_PATH',Q/'screener.json')]
for p in patchers:p.start()
app=create_app(start_background=False)
from flask import request,jsonify
@app.route('/__qa/state',methods=['GET','POST'])
def qa_state():
 if request.method=='POST':state.update(request.get_json() or {})
 return jsonify(state=state,events=events,external=external)
server=make_server('127.0.0.1',5014,app,threaded=True)
server.serve_forever()
