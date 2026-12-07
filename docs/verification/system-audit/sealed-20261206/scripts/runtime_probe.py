import os,sys,json,subprocess,time,requests,hashlib
from pathlib import Path
ROOT=Path(r'D:\Graduate project\Graduate project');OUT=Path(__file__).resolve().parents[1];env=os.environ.copy();env.update(PYTHONPATH=str(OUT/'runtime-observer')+os.pathsep+str(ROOT),PHOBERT_AUDIT_OUT=str(OUT),STOCK_ANALYZE_DB=str(OUT/'qa.sqlite'),NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='false',SENTIMENT_MODEL_PATH=str(ROOT/'ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth'))
# Force no alternative checkpoint; all preprocessing/device settings otherwise come from normal backend configuration.
child=subprocess.Popen(['pwsh','-NoProfile','-File',str(ROOT/'run.ps1'),'-Port','5012'],cwd=ROOT,env=env,stdout=open(OUT/'logs/flask.out.log','w',encoding='utf-8'),stderr=open(OUT/'logs/flask.err.log','w',encoding='utf-8'),creationflags=subprocess.CREATE_NO_WINDOW)
base='http://127.0.0.1:5012';runtime=None
try:
 for _ in range(100):
  try:runtime=requests.get(base+'/api/diagnostics/runtime',timeout=1).json();break
  except requests.RequestException:time.sleep(.4)
 assert runtime,'Flask not ready';(OUT/'api/runtime.json').write_text(json.dumps(runtime,ensure_ascii=False,indent=2),encoding='utf-8');print('Flask ready PID',runtime['pid'],flush=True)
 status=requests.get(base+'/api/ai/sentiment/status',timeout=180);assert status.status_code==200 and status.json()['loaded'];(OUT/'api/predictor-status.json').write_text(json.dumps(status.json(),ensure_ascii=False,indent=2),encoding='utf-8');print('Loaded actual checkpoint',status.json()['checkpoint_sha256'],flush=True)
 samples=['HPG công bố lợi nhuận quý III tăng trưởng &amp; doanh_thu ổn định!!!','Báo cáo tài chính của doanh nghiệp. '*90,'<b>\u200b</b>'];answers=[]
 for text in samples:
  r=requests.post(base+'/api/ai/sentiment/predict',json={'text':text},timeout=90);answers.append({'input':text,'http_status':r.status_code,'response':r.json()})
 (OUT/'api/predictions-smoke.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
 trace=json.loads((OUT/'api/runtime-trace.json').read_text(encoding='utf-8'));loaded=next(e for e in trace if e['kind']=='loaded');assert loaded['mapping']=={'0':'negative','1':'neutral','2':'positive'};assert loaded['max_length']==256;assert any(e['kind']=='tokenizer_call' and e['untruncated_lengths'][0]>256 and e['actual_nonpadding_lengths'][0]==256 for e in trace);print('Observed tokenizer lengths',[e['actual_nonpadding_lengths'] for e in trace if e['kind']=='tokenizer_call'],flush=True)
finally:
 if runtime:
  subprocess.run(['taskkill','/PID',str(runtime['pid']),'/F'],capture_output=True)
 else:child.terminate()
