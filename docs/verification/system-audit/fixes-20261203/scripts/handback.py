import json,re,sqlite3,os,subprocess,requests
from pathlib import Path
from dotenv import dotenv_values
ROOT=Path.cwd();OUT=ROOT/'docs/verification/system-audit/fixes-20261203';bad=[]
for report in [OUT/'report.md',OUT.parent/'report.md']:
 for label,target in re.findall(r'\[([^\]]*)\]\(([^)]+)\)',report.read_text(encoding='utf-8')):
  if not target.startswith(('http:','https:','#','/')) and not (report.parent/target.split('#')[0]).exists():bad.append(str(report)+' -> '+target)
assert not bad,bad
secret=dotenv_values(ROOT/'.env').get('FHSC_API_KEY') or os.environ.get('FHSC_API_KEY');hits=[]
if secret:
 for p in OUT.rglob('*'):
  if p.is_file() and p.suffix.lower() in ['.json','.log','.md','.py','.html','.txt'] and secret.encode() in p.read_bytes():hits.append(str(p))
assert not hits,'Credential appeared in evidence'
with sqlite3.connect(ROOT/'data/stock_analyze.db') as c:personal={t:[list(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY id')] for t in ['watchlist','holdings']}
assert personal==json.loads((OUT/'before/personal-rows.json').read_text(encoding='utf-8'))
# Stop only the isolated QA instance, leaving the user's URL and restored Ollama running.
qa=requests.get('http://127.0.0.1:5012/api/diagnostics/runtime').json();pid=int(subprocess.check_output(['pwsh','-NoProfile','-Command','Get-NetTCPConnection -State Listen -LocalPort 5012 | Select-Object -ExpandProperty OwningProcess -Unique'],text=True).strip());assert pid==qa['pid'] and Path(qa['repo'])==ROOT;subprocess.run(['taskkill','/PID',str(pid),'/F'],capture_output=True,check=True)
main=requests.get('http://127.0.0.1:5000/api/diagnostics/runtime').json();tags=requests.get('http://localhost:11434/api/tags').json();assert any(m['name']=='qwen3:4b-instruct-2507-q4_K_M' for m in tags['models'])
result={'main':main,'qa_stopped':qa,'ollama':tags,'personal_rows_unchanged':True,'report_links_ok':True,'fhsc_key_absent_from_evidence':True,'user_cases':{'passed':38,'failed':0,'unverified':1,'not_rerun':0},'unittest':{'passed':344,'seconds':87.056}}
(OUT/'api/handback.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
with (ROOT/'docs/SESSION_HANDOFF.txt').open('a',encoding='utf-8') as f:f.write('\n\n=== 2026-12-04 — close M04/F04 display audit ===\nDisplay fingerprint babb8e6ae47682a1 on dirty cd0f683. Changed static/js/common.js (signalInfo/fundamentalAssessment), reports_page.js, analysis_page.js, dashboard_page.js; tests/test_display_result_consistency.py 11 targeted regressions. No formula/data/schema/model changes. M04 PVD2026-12-01 empty-signals no longer defaults toWATCH inReports/Dashboard; PVD2026-11-30 explicitWATCH remains. F04 PVD2026-11-20Q3/2026 overview usesfundamental component51 matchingstrip,legacy28 preserved. Four matched1440x900 photos,scrollM04=0/F04=381,sourceJSON/rows unchanged. Current report docs/verification/system-audit/report.md; detailed/evidence fixes-20261203/. Original report report-before-20261203.md. Reran39user cases:38pass/0fail/1unverified,0inherited.344unittests pass87.056s. LatestHPGlive job69f8e10aaec145a3a76ba1bf16d297c3 price9.381s/full94.848s/53FHSC HTTP,complete;leave/F5/twotabs samejob. PhoBERTreal inference works,independent eval still unverified: externalCSV D:/Sentiment VietNam/final_dataset.csv9903labels(0:2022,1:4397,2:3484),no split/hashlineage todeployed1b8674...;repooldreport2008tests/labelnames reversed,externaloldpth2d6a...different;D:/phobert_finetuned.pthmatchesdeployed. Do not claimmacroF1. Main5000 stayson,QA5012stopped,OllamaCLIrestoredDstore. Personalwatchlist/holdings exactrowsunchanged.\n')
print('PASS links, credentials, personal data; QA stopped, main5000+Qwen ready;38/0/1 and344unittest')
