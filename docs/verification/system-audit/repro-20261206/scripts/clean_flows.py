import os,sys,json,subprocess,time,threading,html
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import requests
ROOT=Path(r'D:\Graduate project\Graduate project');OUT=Path(__file__).resolve().parents[1];info=json.loads((OUT/'api/environment.json').read_text(encoding='utf-8'));PY=info['python'];BASE='http://127.0.0.1:5012'
titles=['Tập đoàn Hòa Phát (HPG) báo lãi 2.500 tỷ đồng, tăng 15% trong quý III.','Ngân hàng Á Châu (ACB) ghi nhận thu nhập lãi thuần 7.200 tỷ đồng, chi phí hoạt động giảm 3%.','PV Drilling (PVD) dự kiến doanh thu 1.800 tỷ đồng từ dịch vụ khoan dầu khí.']
xml='<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>QA RSS replay</title>'
for i,t in enumerate(titles):xml+=f'<item><title><![CDATA[{t}]]></title><description>Kiểm chứng pipeline, không phải tin thật.</description><link>https://example.org/qa-phobert-{i}-20261206</link><pubDate>Sun, 06 Dec 2026 01:00:00 +0700</pubDate></item>'
xml+='</channel></rss>';(OUT/'fixture.rss').write_text(xml,encoding='utf-8')
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):self.send_response(200);self.send_header('Content-Type','application/rss+xml; charset=utf-8');self.end_headers();self.wfile.write(xml.encode())
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();config={'sources':[{'id':'qa_rss','label':'QA RSS replay','enabled':True,'feeds':[{'id':'qa_feed','url':f'http://127.0.0.1:{server.server_port}/feed','enabled':True,'verified':True}]}]};(OUT/'news-config.json').write_text(json.dumps(config),encoding='utf-8')
env=os.environ.copy();env.update(PYTHONPATH=str(OUT/'observer')+os.pathsep+str(ROOT),PHOBERT_AUDIT_OUT=str(OUT),STOCK_ANALYZE_DB=str(OUT/'qa.sqlite'),NEWS_PROVIDER='multi_source_rss',NEWS_SOURCES_CONFIG=str(OUT/'news-config.json'),NEWS_ENABLED_SOURCES='',NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='false',SENTIMENT_MODEL_PATH=str(ROOT/'ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth'))
# Only prepare positions in the isolated QA database. No stock-source validation or personal DB changes.
subprocess.run([PY,'-c',"from database import init_db,upsert_holding;init_db();[upsert_holding(s,1,1) for s in ['HPG','ACB','PVD']]"],cwd=ROOT,env=env,check=True,stdout=open(OUT/'logs/db-setup.log','w'),stderr=subprocess.STDOUT)
child=subprocess.Popen(['pwsh','-NoProfile','-File',str(ROOT/'run.ps1'),'-Python',PY,'-Port','5012'],cwd=ROOT,env=env,stdout=open(OUT/'logs/flask.out.log','w',encoding='utf-8'),stderr=open(OUT/'logs/flask.err.log','w',encoding='utf-8'),creationflags=subprocess.CREATE_NO_WINDOW);runtime=None;proof={'titles':titles,'rss_kind':'synthetic local RSS served over HTTP, parsed by production RSS provider','records':[]}
def record(name,r,started):
 data={'case':name,'http_status':r.status_code,'seconds':round(time.perf_counter()-started,3),'response':r.json()};proof['records'].append(data);(OUT/'api/flows.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print(name,r.status_code,data['seconds'],flush=True);return data['response']
try:
 for _ in range(150):
  try:runtime=requests.get(BASE+'/api/diagnostics/runtime',timeout=1).json();break
  except requests.RequestException:time.sleep(.4)
 assert runtime,'Flask startup failed; inspect flask.err.log';proof['runtime']=runtime;assert Path(runtime['python'])==Path(PY);print('Clean Flask PID',runtime['pid'],runtime['python'],flush=True)
 start=time.perf_counter();status=record('status',requests.get(BASE+'/api/ai/sentiment/status',timeout=200),start);assert status['checkpoint_sha256']=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9' and status['loaded']
 for i,t in enumerate(titles):
  start=time.perf_counter();record('manual-'+str(i),requests.post(BASE+'/api/ai/sentiment/predict',json={'text':t},timeout=90),start)
 start=time.perf_counter();rss=record('rss-refresh',requests.post(BASE+'/api/portfolio/news/refresh',json={},timeout=120),start);assert rss['analyzed']==3,rss
 start=time.perf_counter();record('rss-feed',requests.get(BASE+'/api/portfolio/news',timeout=20),start)
 start=time.perf_counter();record('max-length',requests.post(BASE+'/api/ai/sentiment/predict',json={'text':'Báo cáo tài chính của doanh nghiệp. '*90},timeout=90),start)
 trace=json.loads((OUT/'api/runtime-trace.json').read_text(encoding='utf-8'));comparisons=[]
 for title in titles:
  found={}
  for e in trace:
   if e['kind']=='tokenizer_call':
    for i,t in enumerate(e['texts']):
     if t==title:
      ids=e['input_ids'][i];mask=e['attention_mask'][i];found[e['route']]={'text':t,'input_ids':ids,'attention_mask':mask,'unpadded_ids':[n for n,m in zip(ids,mask) if m]}
  assert set(found)=={'manual','rss'},found
  same=found['manual']['unpadded_ids']==found['rss']['unpadded_ids'];assert same;comparisons.append({'title':title,'train_verified':False,'train_comparison':None,'flask':found,'nonpadding_tokens_equal':same,'full_vectors_equal':found['manual']['input_ids']==found['rss']['input_ids'] and found['manual']['attention_mask']==found['rss']['attention_mask']})
 (OUT/'api/token-parity.json').write_text(json.dumps(comparisons,ensure_ascii=False,indent=2),encoding='utf-8');print('Manual/RSS parity PASS for3titles; training side unverified',flush=True)
 # Real stock requests sequentially. A source error is recorded, never relabeled as a dependency success.
 start=time.perf_counter();record('screener-live',requests.post(BASE+'/api/screener/run',json={'symbols':'HPG'},timeout=300),start)
 start=time.perf_counter();accepted=record('analysis-submit-live',requests.post(BASE+'/api/analysis-jobs',json={'symbol':'HPG','chart_days':90},timeout=40),start)
 if accepted.get('job'):
  job=accepted['job']['id'];start=time.perf_counter()
  for _ in range(240):
   r=requests.get(BASE+'/api/analysis-jobs/'+job,timeout=20);d=r.json()
   if d['job']['state'] in ['complete','partial','failed','interrupted']:break
   time.sleep(1)
  record('analysis-final-live',r,start)
finally:
 server.shutdown()
 if runtime:subprocess.run(['taskkill','/PID',str(runtime['pid']),'/F'],capture_output=True)
 else:child.terminate()
