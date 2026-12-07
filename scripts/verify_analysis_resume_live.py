"""Real FHSC on run.ps1 QA5004: leave/return, dedupe, F5, two tabs and HPG->ACB."""
import json,time,re
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import requests
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/"docs/verification/analysis-resume";BASE="http://127.0.0.1:5004";LOG=Path.home()/"AppData/Local/Temp/analysis-resume-after.err.log"
network=[];errors=[];progress=[];result={"mode":"live FHSC; run.ps1 QA5004, initially empty analysis cache","network":network,"js_errors":errors,"progress":progress,"runtime":requests.get(BASE+'/api/diagnostics/runtime').json()}
def save():(OUT/'after-live.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
def count_http():return sum('HTTP Request:' in x and 'open-api.fhsc.com.vn/' in x for x in LOG.read_text(encoding='utf8').splitlines())
def state(job):
 r=requests.get(BASE+'/api/analysis-jobs/'+job,timeout=15);r.raise_for_status();v=r.json();progress.append({'id':job,'state':v['job']['state'],'technical':v['job']['technical_state'],'financial':v['job']['financial_state'],'at':time.time()});save();return v

def wait_job(job,states=('complete','partial','failed','interrupted'),timeout=250):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  v=state(job)
  if v['job']['state'] in states:return v
  time.sleep(.8)
 raise AssertionError('job timeout '+job)

def attach(p):
 p.on('pageerror',lambda e:errors.append(str(e)))
 def response(r):
  if '/api/analysis-' not in r.url:return
  record={'url':r.url,'method':r.request.method,'status':r.status,'request_id':r.headers.get('x-request-id'),'at':time.time()}
  try:
   v=r.json();record['job_id']=(v.get('job') or {}).get('id');record['state']=(v.get('job') or {}).get('state')
  except Exception:pass
  network.append(record)
 p.on('response',response)

def job_dom(p):return p.locator('#analysisStatus').get_attribute('data-job-id')

def cached(p,symbol,job):
 p.wait_for_url('**/analysis/'+symbol+'*');p.wait_for_selector('#analysisQuote .instrument-price',timeout=15000);p.wait_for_function('id=>document.querySelector("#analysisStatus").dataset.jobId===id',arg=job)

with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);context=browser.new_context(viewport={'width':1440,'height':900});page=context.new_page();attach(page)
 page.goto(BASE+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill('HPG');start=time.perf_counter()
 with page.expect_response(lambda r:'/api/analysis-jobs'==urlsplit(r.url).path and r.request.method=='POST') as ack:
  page.locator('#analysisSymbolForm button').click()
 reply=ack.value
 try:registered=reply.json();body_via_state=False
 except Exception:registered=requests.get(BASE+'/api/analysis-state/HPG?chart_days=90',timeout=10).json();body_via_state=True
 first=registered['job']['id'];result['registration']={'id':first,'seconds':time.perf_counter()-start,'status':reply.status,'request_id':reply.headers.get('x-request-id'),'initial_state':registered['job'],'body_read_via_state_after_navigation':body_via_state}
 try:page.goto(BASE+'/watchlist',wait_until='networkidle')
 except Exception:page.goto(BASE+'/watchlist',wait_until='networkidle')
 page.wait_for_url('**/watchlist');result['left_immediately_after_ack']=True;save()
 first_done=wait_job(first);result['first_finished_while_away']={'seconds':time.perf_counter()-start,'job':first_done['job'],'fhsc_total':count_http()};save()
 assert first_done['job']['state']=='complete',first_done['job']
 (OUT/'HPG-first-result.json').write_text(json.dumps(first_done,ensure_ascii=False,indent=2),encoding='utf8')
 # Return through sidebar; no input/click Analyze required.
 before=count_http();page.locator('a[href="/analysis"]').first.click();cached(page,'HPG',first);page.locator('[data-tab="fundamental"]').click();page.wait_for_selector('#valuationGroup')
 page.screenshot(path=str(OUT/'after-return-HPG.png'),full_page=True)
 page.reload(wait_until='networkidle');cached(page,'HPG',first);assert page.locator('[data-tab="fundamental"]').get_attribute('aria-selected')=='true'
 other=context.new_page();attach(other);other.goto(BASE+'/analysis/HPG',wait_until='networkidle');cached(other,'HPG',first)
 for _ in range(3):page.locator('#analysisSymbolForm button').click();page.wait_for_timeout(120)
 page.locator('.analysis-recent-link').filter(has_text='HPG').first.click();cached(page,'HPG',first)
 for _ in range(8):requests.get(BASE+'/api/analysis-jobs/'+first,timeout=15).raise_for_status()
 assert count_http()==before;result['cache_resume_checks']={'job_id':first,'f5_selected_tab':'fundamental','two_tabs_same_id':job_dom(other)==first,'repeat_clicks_same_id':job_dom(page)==first,'extra_fhsc_requests':count_http()-before};other.close();save()
 # Add ACB through the existing Watchlist UI; its price-only request is outside analysis jobs.
 page.goto(BASE+'/watchlist',wait_until='networkidle');page.locator('#watchSymbol').fill('ACB');page.locator('#watchAddForm button').click();page.wait_for_selector('#watchBody a[href="/analysis/ACB"]',timeout=60000)
 page.locator('a[href="/analysis"]').first.click();cached(page,'HPG',first)
 with page.expect_response(lambda r:urlsplit(r.url).path=='/api/analysis-jobs' and r.request.method=='POST') as refreshed:
  page.locator('#refreshAnalysis').click()
 second=refreshed.value.json()['job']['id'];assert second!=first
 deadline=time.monotonic()+30
 while time.monotonic()<deadline:
  v=state(second)
  if v['job']['technical_state']=='complete' and v['job']['financial_state']=='running':break
  time.sleep(.2)
 assert v['job']['technical_state']=='complete' and v['job']['financial_state']=='running',v['job'];result['left_after_price_before_finance']={'id':second,'state':v['job']};page.locator('.analysis-workbench-head').screenshot(path=str(OUT/'after-price-refresh.png'))
 page.locator('a[href="/watchlist"]').first.click();page.wait_for_url('**/watchlist');page.wait_for_selector('#watchBody a[href="/analysis/ACB"]');page.locator('#watchBody a[href="/analysis/ACB"]').click();page.wait_for_url('**/analysis/ACB*')
 page.wait_for_function('()=>Boolean(document.querySelector("#analysisStatus").dataset.jobId)');acb=job_dom(page);assert acb not in [first,second];assert 'ACB' in page.locator('h1').inner_text();result['explicit_ACB_link_overrides_HPG_memory']={'id':acb,'state':state(acb)['job']['state']}
 page.locator('a[href="/watchlist"]').first.click();page.wait_for_url('**/watchlist');second_done=wait_job(second);acb_done=wait_job(acb);assert second_done['job']['state']=='complete',second_done['job'];assert acb_done['job']['state']=='complete',acb_done['job'];result['second_HPG']=second_done['job'];result['ACB']=acb_done['job'];save()
 (OUT/'HPG-refreshed-result.json').write_text(json.dumps(second_done,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'ACB-result.json').write_text(json.dumps(acb_done,ensure_ascii=False,indent=2),encoding='utf8')
 before=count_http();page.locator('a[href="/analysis"]').first.click();cached(page,'ACB',acb);assert 'HPG' not in page.locator('h1').inner_text();page.locator('[data-tab="fundamental"]').click();page.wait_for_selector('#valuationGroup');page.screenshot(path=str(OUT/'after-return-ACB.png'),full_page=True)
 page.locator('.analysis-recent-link').filter(has_text='HPG').first.click();cached(page,'HPG',second);assert page.locator('[data-tab="fundamental"]').get_attribute('aria-selected')=='true';page.reload(wait_until='networkidle');cached(page,'HPG',second);assert count_http()==before;result['post_completion_navigation_extra_fhsc']=count_http()-before
 page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(200);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.screenshot(path=str(OUT/'after-mobile.png'),full_page=True)
 assert not errors,errors;browser.close()
log=LOG.read_text(encoding='utf8');per_job={}
for job in [first,second,acb]:
 start=log.index('analysis_job start id='+job);end=log.index('analysis_job finish id='+job,start);segment=log[start:end]
 per_job[job]={'worker_starts':log.count('analysis_job start id='+job),'technical_phases':log.count('analysis_job phase id='+job),'fhsc_requests':sum('HTTP Request:' in x and 'open-api.fhsc.com.vn/' in x for x in segment.splitlines()),'stock_history_requests':sum('/quotes/stocks/' in x and '/history' in x and 'HTTP Request:' in x for x in segment.splitlines())}
 assert per_job[job]['worker_starts']==1 and per_job[job]['technical_phases']==1 and per_job[job]['stock_history_requests']==1,per_job[job]
result['per_job']=per_job;save();(OUT/'after-fhsc-log.txt').write_text('\n'.join(x for x in log.splitlines() if 'HTTP Request:' in x or 'analysis_job ' in x),encoding='utf8')
print(json.dumps({'registration_seconds':result['registration']['seconds'],'first_seconds':result['first_finished_while_away']['seconds'],'cache_checks':result['cache_resume_checks'],'per_job':per_job,'navigation_extra_fhsc':result['post_completion_navigation_extra_fhsc']},ensure_ascii=False))
