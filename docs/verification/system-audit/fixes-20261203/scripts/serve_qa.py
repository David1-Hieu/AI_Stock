import os,sys,subprocess,json
from pathlib import Path
ROOT=Path('D:\\Graduate project\\Graduate project');os.chdir(ROOT);sys.path.insert(0,str(ROOT));OUT=ROOT/'docs/verification/system-audit/fixes-20261203';DB=OUT/'qa.sqlite'
os.environ.update(STOCK_ANALYZE_DB=str(DB),NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='true',SENTIMENT_DEVICE='cpu')
from services.news_scheduler import ProcessFileLock
lock=ProcessFileLock(str(DB)+'.exchange-eod-leader.lock');assert lock.acquire()
try:
 with (OUT/'logs/flask.out.log').open('w',encoding='utf-8') as stdout,(OUT/'logs/flask.err.log').open('w',encoding='utf-8') as stderr:
  child=subprocess.Popen(['pwsh','-NoProfile','-File',str(ROOT/'run.ps1'),'-Port','5012'],cwd=ROOT,env=os.environ,stdout=stdout,stderr=stderr,creationflags=subprocess.CREATE_NO_WINDOW)
  (OUT/'qa-launch.json').write_text(json.dumps({'controller_pid':os.getpid(),'pwsh_pid':child.pid,'database':str(DB),'command':['pwsh','-NoProfile','-File',str(ROOT/'run.ps1'),'-Port','5012'],'eod':'leader lock held by QA controller; no automatic source calls','rss_enabled':False}),encoding='utf-8');child.wait()
finally:lock.release()
