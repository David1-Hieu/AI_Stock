import json,time
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/analysis-resume';BASE='http://127.0.0.1:5004';LOG=Path.home()/'AppData/Local/Temp/analysis-resume-final-live.err.log'
def count():return sum('HTTP Request:' in x and 'open-api.fhsc.com.vn/' in x for x in LOG.read_text(encoding='utf8').splitlines())
errors=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.on('pageerror',lambda e:errors.append(str(e)));before=count();p.goto(BASE+'/analysis/HPG',wait_until='networkidle');p.wait_for_selector('#analysisQuote .instrument-price');assert count()==before
 old=p.locator('#analysisStatus').get_attribute('data-job-id');start=time.perf_counter()
 with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')) as reply:p.locator('#refreshAnalysis').click()
 view=reply.value.json();job=view['job']['id'];assert job!=old;registration=time.perf_counter()-start
 p.locator('a[href="/ai-reports"]').first.click();p.wait_for_url('**/ai-reports');deadline=time.monotonic()+240
 while time.monotonic()<deadline:
  view=requests.get(BASE+'/api/analysis-jobs/'+job,timeout=15).json()
  if view['job']['state'] not in ['queued','running']:break
  p.wait_for_timeout(700)
 elapsed=time.perf_counter()-start
 raw=count()-before;p.locator('a[href="/analysis"]').first.click();p.wait_for_url('**/analysis/HPG*');p.wait_for_selector('#analysisQuote .instrument-price');assert p.locator('#analysisStatus').get_attribute('data-job-id')==job;assert count()-before==raw;p.screenshot(path=str(OUT/'final-refresh-return.png'),full_page=True)
 legacy=requests.get(BASE+'/api/analysis-data/HPG?chart_days=90&scope=technical',timeout=30);assert legacy.status_code==200
 assert legacy.json()['technical']['last_price']==view['result']['technical']['last_price'];assert legacy.json()['technical']['last_date']==view['result']['technical']['last_date'];b.close()
assert not errors,errors
log=LOG.read_text(encoding='utf8');segment=log[log.index('analysis_job start id='+job):log.index('analysis_job finish id='+job)]
result={'mode':'final code, live FHSC, run.ps1 restarted with existing SQLite results','job':view['job'],'result':view['result'],'registration_seconds':registration,'terminal_state':view['job']['state'],'full_seconds':elapsed,'fhsc_job_requests':raw,'worker_starts':log.count('analysis_job start id='+job),'stock_history_requests':sum('HTTP Request:' in x and '/quotes/stocks/' in x and '/history' in x for x in segment.splitlines()),'restore_after_restart_requests':0,'return_requests':0,'legacy_technical_status':legacy.status_code,'legacy_technical':legacy.json()['technical'],'legacy_extra_fhsc':count()-before-raw,'js_errors':errors}
(OUT/'final-live-refresh.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'final-live-source.txt').write_text('\n'.join(x for x in log.splitlines() if 'HTTP Request:' in x or 'analysis_job ' in x),encoding='utf8')
print(json.dumps({k:v for k,v in result.items() if k not in ['result','legacy_technical','job']},ensure_ascii=False))

assert view['job']['state']=='complete',view['job']['errors']
