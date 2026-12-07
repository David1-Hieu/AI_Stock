"""Final smoke on the user's run.ps1 / localhost:5000, real FHSC."""
import json,time
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parents[1]/'docs/verification/analysis-resume'
BASE='http://127.0.0.1:5000';LOG=Path.home()/'AppData/Local/Temp/analysis-resume-production.err.log'
network=[];errors=[];start=time.perf_counter()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('response',lambda r:network.append({'url':r.url,'status':r.status,'request_id':r.headers.get('x-request-id')}) if '/api/analysis-' in r.url else None)
 p.goto(BASE+'/analysis',wait_until='networkidle');p.locator('#analysisSymbolInput').fill('HPG');start=time.perf_counter()
 with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')) as ack:p.locator('#analysisSymbolForm button').click()
 try:view=ack.value.json()
 except Exception:view=requests.get(BASE+'/api/analysis-state/HPG',timeout=10).json()
 job=view['job']['id'];registration=time.perf_counter()-start
 p.goto(BASE+'/ai-reports',wait_until='networkidle')
 deadline=time.monotonic()+240
 while time.monotonic()<deadline:
  view=requests.get(BASE+'/api/analysis-jobs/'+job,timeout=15).json()
  if view['job']['state'] not in ['queued','running']:break
  p.wait_for_timeout(800)
 elapsed=time.perf_counter()-start
 def source_count():return sum('HTTP Request:' in x and 'open-api.fhsc.com.vn/' in x for x in LOG.read_text(encoding='utf8').splitlines())
 before=source_count();p.locator('a[href="/analysis"]').first.click();p.wait_for_url('**/analysis/HPG*');p.wait_for_selector('#analysisQuote .instrument-price');assert p.locator('#analysisStatus').get_attribute('data-job-id')==job
 p.locator('[data-tab="fundamental"]').click();p.wait_for_selector('#valuationGroup');p.screenshot(path=str(OUT/'release-fundamental.png'),full_page=True)
 p.reload(wait_until='networkidle');p.wait_for_selector('#valuationGroup');assert p.locator('[data-tab="fundamental"]').get_attribute('aria-selected')=='true'
 p.locator('[data-tab="technical"]').click();p.screenshot(path=str(OUT/'release-chart.png'),full_page=True);extra=source_count()-before;b.close()
s=LOG.read_text(encoding='utf8');seg=s[s.index('analysis_job start id='+job):s.index('analysis_job finish id='+job)]
result={'mode':'real FHSC on user URL localhost:5000, run.ps1 after restart','runtime':requests.get(BASE+'/api/diagnostics/runtime').json(),'job':view['job'],'result':view['result'],'registration_seconds':registration,'elapsed_seconds':elapsed,'fhsc_job_requests':sum('HTTP Request:' in x and 'open-api.fhsc.com.vn/' in x for x in seg.splitlines()),'fhsc_return_and_f5':extra,'worker_starts':s.count('analysis_job start id='+job),'stock_history_requests':sum('HTTP Request:' in x and '/quotes/stocks/' in x and '/history' in x for x in seg.splitlines()),'network':network,'js_errors':errors}
(OUT/'release-live.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'release-source.txt').write_text('\n'.join(x for x in s.splitlines() if 'HTTP Request:' in x or 'analysis_job ' in x),encoding='utf8')
print(json.dumps({k:v for k,v in result.items() if k not in ['result','network','runtime','job']},ensure_ascii=False));assert view['job']['state']=='complete',view['job']['errors'];assert extra==0;assert not errors,errors
