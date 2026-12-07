import os,sys,json,hashlib,sqlite3,subprocess,requests,struct
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[4];os.chdir(ROOT);sys.path.insert(0,str(ROOT));OUT=ROOT/'docs/verification/system-audit';before=json.loads((OUT/'manifest-before.json').read_text(encoding='utf-8'))
with sqlite3.connect(ROOT/'data/stock_analyze.db') as c:personal={table:[list(row) for row in c.execute('SELECT * FROM '+table+' ORDER BY id')] for table in ['watchlist','holdings']}
assert personal==before['personal_data_before'],'personal data changed'
source={}
for directory in ['agent','ai','routes','services','database','monitoring','screening','data/providers','templates','static','tests']:
 for file in (ROOT/directory).rglob('*'):
  if file.is_file() and file.suffix in ['.py','.js','.css','.html'] and '__pycache__' not in str(file):source[str(file.relative_to(ROOT)).replace(chr(92),'/')]=hashlib.sha256(file.read_bytes()).hexdigest()
for name in ['app.py','fundamental.py','technical.py','run.ps1','requirements.txt']:
 source[name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
fingerprint=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest();images=[]
for file in sorted((OUT/'images').glob('*.png')):
 raw=file.read_bytes();w,h=struct.unpack('>II',raw[16:24]);images.append({'file':file.name,'width':w,'height':h,'sha256':hashlib.sha256(raw).hexdigest()});assert (w,h) in [(1440,900),(390,844)],file
runtime={str(port):requests.get(f'http://127.0.0.1:{port}/api/diagnostics/runtime',timeout=15).json() for port in [5000,5012]}
result={'checked_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'git_head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'dirty':True,'source_fingerprint_sha256':fingerprint,'source_sha256':source,'runtime':runtime,'personal_watchlist_holdings_unchanged':True,'personal_row_counts':{k:len(v) for k,v in personal.items()},'images':images,'ollama':json.loads((OUT/'api/ollama-final.json').read_text(encoding='utf-8'))}
(OUT/'manifest-final.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
os.environ.update(STOCK_ANALYZE_DB=str(OUT/'qa.sqlite'),AI_STOCK_MANAGED_RUN='0',NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='true')
from app import create_app
routes=[{'path':str(r),'endpoint':r.endpoint,'methods':sorted(r.methods-{'HEAD','OPTIONS'})} for r in create_app().url_map.iter_rules()]
(OUT/'api/routes.json').write_text(json.dumps(routes,ensure_ascii=False,indent=2),encoding='utf-8');print('Manifest',fingerprint[:16],len(source),'sources',len(images),'images; personal rows unchanged',result['personal_row_counts'])
