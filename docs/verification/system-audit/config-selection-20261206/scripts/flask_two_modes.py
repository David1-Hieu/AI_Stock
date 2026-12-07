import os,sys,json,subprocess,time,threading,shutil
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import requests
ROOT=Path(__file__).resolve().parents[5];OUT=Path(__file__).resolve().parents[1];PY=sys.executable;BASE='http://127.0.0.1:5012'
(OUT/'observer').mkdir(exist_ok=True);shutil.copyfile(ROOT/'docs/verification/system-audit/provided-train-20261206/observer/sitecustomize.py',OUT/'observer/sitecustomize.py')
titles=['Chứng khoán ngày 11/2: FPT, HPG tăng trở lại, VN-Index chốt phiên trong sắc xanh','Hòa Phát công bố lợi nhuận sau thuế tăng 25% trong quý III.','PV Drilling ghi nhận doanh thu 2.000 tỷ đồng và lợi nhuận tăng trưởng.']
xml='<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Configuration QA replay</title>'+''.join(f'<item><title><![CDATA[{t}]]></title><link>https://example.org/config-selection-{i}</link><pubDate>Sun, 06 Dec 2026 01:00:00 +0700</pubDate></item>' for i,t in enumerate(titles))+'</channel></rss>'
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):self.send_response(200);self.send_header('Content-Type','application/rss+xml; charset=utf-8');self.end_headers();self.wfile.write(xml.encode())
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
config={'sources':[{'id':'qa_rss','label':'QA RSS replay','enabled':True,'feeds':[{'id':'qa_feed','url':f'http://127.0.0.1:{server.server_port}/feed','enabled':True,'verified':True}]}]};(OUT/'rss-config.json').write_text(json.dumps(config),encoding='utf-8')
baseenv=os.environ.copy();baseenv.update(PYTHONPATH=str(OUT/'observer')+os.pathsep+str(ROOT),STOCK_ANALYZE_DB=str(OUT/'qa-cache.sqlite'),NEWS_PROVIDER='multi_source_rss',NEWS_SOURCES_CONFIG=str(OUT/'rss-config.json'),NEWS_ENABLED_SOURCES='',NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='false',SENTIMENT_MODEL_PATH=str(ROOT/'ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth'))
# sitecustomize requires output path even for initialization.
baseenv['PHOBERT_AUDIT_OUT']=str(OUT)
subprocess.run([PY,'-c',"from database import init_db,upsert_holding;init_db();[upsert_holding(s,1,1) for s in ['HPG','PVD','FPT']]"],cwd=ROOT,env=baseenv,check=True,capture_output=True)
proof={'rss':'Synthetic HTTP fixture only; no final RSS gold data consumed','titles':titles,'phases':{}}
def save():(OUT/'api/flask-two-modes.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
try:
 for enabled in [False,True]:
  name='on' if enabled else 'off';phase=OUT/name;[(phase/x).mkdir(parents=True,exist_ok=True) for x in ['api','logs']];env=baseenv.copy();env.update(PHOBERT_AUDIT_OUT=str(phase),SENTIMENT_WORD_SEGMENTATION=str(enabled).lower());runtime=None;child=None;events=[];proof['phases'][name]={'events':events}
  def call(label,method,path,body=None):
   start=time.perf_counter();r=requests.request(method,BASE+path,json=body,timeout=200);data=r.json();events.append({'case':label,'status':r.status_code,'seconds':round(time.perf_counter()-start,3),'response':data});save();print(name,label,r.status_code,events[-1]['seconds'],flush=True);assert r.status_code==200;return data
  try:
   child=subprocess.Popen(['pwsh','-NoProfile','-File',str(ROOT/'run.ps1'),'-Python',PY,'-Port','5012'],cwd=ROOT,env=env,stdout=open(phase/'logs/flask.out.log','w',encoding='utf-8'),stderr=open(phase/'logs/flask.err.log','w',encoding='utf-8'),creationflags=subprocess.CREATE_NO_WINDOW)
   for _ in range(180):
    try:runtime=requests.get(BASE+'/api/diagnostics/runtime',timeout=1).json();break
    except requests.RequestException:time.sleep(.4)
   assert runtime,'QA startup failed';assert Path(runtime['python'])==Path(PY);proof['phases'][name]['runtime']=runtime
   before=call('feed-before-load','GET','/api/portfolio/news');assert all(x.get('label') is None for x in before['data']),before
   status=call('status','GET','/api/ai/sentiment/status');assert status['word_segmentation']==enabled and status['checkpoint_sha256']=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9'
   proof['phases'][name]['model_status']=status
   for i,title in enumerate(titles):call('manual-'+str(i),'POST','/api/ai/sentiment/predict',{'text':title})
   refresh=call('rss-refresh','POST','/api/portfolio/news/refresh',{});assert refresh['analyzed']==3,refresh
   repeat=call('rss-cached-refresh','POST','/api/portfolio/news/refresh',{});assert repeat['analyzed']==0,repeat
   call('rss-feed','GET','/api/portfolio/news')
   call('max-length','POST','/api/ai/sentiment/predict',{'text':'Báo cáo tài chính của doanh nghiệp. '*90})
   trace=json.loads((phase/'api/runtime-trace.json').read_text(encoding='utf-8'));pairs=[]
   for title in titles:
    prep=next(e['tokenizer_text'] for e in trace if e['kind']=='prepare_text' and e['original']==title);found={}
    for e in trace:
     if e['kind']=='tokenizer_call':
      for i,text in enumerate(e['texts']):
       if text==prep:
        ids=e['input_ids'][i];mask=e['attention_mask'][i];found[e['route']]={'text':text,'input_ids':ids,'attention_mask':mask,'nonpadding_ids':[v for v,m in zip(ids,mask) if m]}
    assert set(found)=={'manual','rss'},found;assert found['manual']['nonpadding_ids']==found['rss']['nonpadding_ids'];pairs.append({'original':title,'paths':found,'nonpadding_equal':True,'full_vectors_equal':found['manual']['input_ids']==found['rss']['input_ids'] and found['manual']['attention_mask']==found['rss']['attention_mask']})
   proof['phases'][name]['parity']=pairs;save()
  finally:
   if runtime:subprocess.run(['taskkill','/PID',str(runtime['pid']),'/F'],capture_output=True)
   elif child:child.terminate()
   if child:
    try:child.wait(timeout=12)
    except subprocess.TimeoutExpired:child.terminate()
 assert proof['phases']['off']['model_status']['model_version']!=proof['phases']['on']['model_status']['model_version'];assert proof['phases']['off']['model_status']['cache_signature']!=proof['phases']['on']['model_status']['cache_signature'];proof['cache_separation']='PASS same QA DB, off->on restart invalidated old results; each mode classified3 then repeat0';save();print('DONE manual/RSS parity and cache modes',flush=True)
finally:server.shutdown()
