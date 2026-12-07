import json,hashlib,sqlite3,subprocess,requests,struct,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).resolve().parents[1]
# Explicit root since this evidence folder is nested below the old audit.
ROOT=Path(r'D:\Graduate project\Graduate project')
with sqlite3.connect(ROOT/'data/stock_analyze.db') as c:personal={t:[list(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY id')] for t in ['watchlist','holdings']}
assert personal==json.loads((OUT/'before/personal-rows.json').read_text(encoding='utf-8'))
files=['static/js/common.js','static/js/dashboard_page.js','static/js/reports_page.js','static/js/analysis_page.js','tests/test_display_result_consistency.py'];hashes={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files};fingerprint=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
images=[]
for p in sorted((OUT/'images').glob('*.png')):
 data=p.read_bytes();w,h=struct.unpack('>II',data[16:24]);images.append({'file':p.name,'viewport':[w,h],'sha256':hashlib.sha256(data).hexdigest()})
before=json.loads((OUT/'api/two-defects-before.json').read_text(encoding='utf-8'));after=json.loads((OUT/'api/two-defects-after.json').read_text(encoding='utf-8'))
assert before['source_recommendations']==after['source_recommendations'];assert before['source_job']==after['source_job']
for key in ['M04','F04']:assert before[key]['viewport']==after[key]['viewport'] and before[key]['scroll']==after[key]['scroll']
manifest={'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'dirty':True,'changed_files_sha256':hashes,'display_fix_fingerprint':fingerprint,'personal_rows_unchanged':True,'recommendation_source_rows_unchanged':True,'selected_job_metadata_unchanged':True,'paired_viewports_and_scroll_identical':True,'images':images,'runtime_qa':requests.get('http://127.0.0.1:5012/api/diagnostics/runtime').json(),'runtime_main':requests.get('http://127.0.0.1:5000/api/diagnostics/runtime').json()}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print('Manifest',fingerprint[:16],len(images),'images; raw rows and matched positions verified')
