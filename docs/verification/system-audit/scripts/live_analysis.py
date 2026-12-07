import sys,json,time,sqlite3,requests,re
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'docs/verification/system-audit';BASE='http://127.0.0.1:5012';trace=[];errors=[];result={'kind':'live FHSC, QA copy, run.ps1'}
DB=OUT/'qa.sqlite';assert str(DB).endswith('system-audit\\qa.sqlite') or str(DB).endswith('system-audit/qa.sqlite')
with sqlite3.connect(DB) as c:
 rows=c.execute("SELECT result_json FROM analysis_jobs WHERE symbol='HPG' AND state='complete' ORDER BY created_at DESC LIMIT 1").fetchone()
 if rows:OUT.joinpath('fixtures/hpg-saved-original.json').write_text(rows[0],encoding='utf-8')
 c.execute("DELETE FROM analysis_successes WHERE job_id IN (SELECT id FROM analysis_jobs WHERE symbol='HPG')");c.execute("DELETE FROM analysis_jobs WHERE symbol='HPG'")
log=OUT/'logs/flask.err.log';offset=log.stat().st_size
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);context=b.new_context(viewport={'width':1440,'height':900},device_scale_factor=1);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(BASE+'/analysis');page.locator('#analysisSymbolInput').fill('HPG');start=time.perf_counter()
 with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')) as reply:page.locator('#analysisSymbolForm button').click()
 try:v=reply.value.json()
 except Exception:v=requests.get(BASE+'/api/analysis-state/HPG?chart_days=90').json()
 job=v['job']['id'];result.update(job_id=job,ack_seconds=round(time.perf_counter()-start,3),ack_status=reply.value.status)
 deadline=time.monotonic()+230;price_at=None;left=False
 while time.monotonic()<deadline:
  v=requests.get(BASE+'/api/analysis-jobs/'+job,timeout=15).json();OUT.joinpath('api/hpg-live-progress.json').write_text(json.dumps({'job':job,'ack_seconds':result['ack_seconds'],'trace':trace},ensure_ascii=False,indent=2),encoding='utf-8');trace.append({'state':v['job']['state'],'tech':v['job']['technical_state'],'financial':v['job']['financial_state'],'elapsed':round(time.perf_counter()-start,3)})
  if v.get('technical_result') and price_at is None:
   price_at=round(time.perf_counter()-start,3);page.wait_for_selector('#analysisQuote .instrument-price',timeout=15000);page.locator('[data-tab="technical"]').click();page.wait_for_timeout(100);page.screenshot(path=str(OUT/'images/03-ky-thuat-hpg-gia-truoc.png'));page.goto(BASE+'/watchlist');left=True
  if v['job']['state'] in ('complete','partial','failed','interrupted'):break
  time.sleep(.6)
 result.update(state=v['job']['state'],price_seconds=price_at,total_seconds=round(time.perf_counter()-start,3),left_after_price=left,job=v['job'],trace=trace,js_errors=errors)
 OUT.joinpath('api/hpg-live-job.json').write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
 if v['job']['state']=='complete':
  page.goto(BASE+'/analysis/HPG');page.wait_for_function('(id)=>window.analysisChatContext?.job_id===id',arg=job);page.locator('[data-tab="fundamental"]').click();page.wait_for_selector('#valuationGroup');page.screenshot(path=str(OUT/'images/04-bctc-hpg-live.png'));page.locator('[data-tab="monitor"]').click();page.wait_for_timeout(200);page.screenshot(path=str(OUT/'images/06-theo-doi-5-phien-hpg.png'));page.reload();page.wait_for_function('(id)=>window.analysisChatContext?.job_id===id',arg=job);result['restored_same_job']=True
  other=page.context.new_page();other.goto(BASE+'/analysis/HPG');other.wait_for_function('(id)=>window.analysisChatContext?.job_id===id',arg=job);result['two_tabs_same_job']=True
 else:
  page.goto(BASE+'/analysis/HPG');page.wait_for_timeout(700);page.screenshot(path=str(OUT/'images/03-ky-thuat-hpg-loi-nguon.png'))
 b.close()
raw=log.read_bytes()[offset:].decode('utf-8',errors='replace');result['fhsc_http_observed']=len([s for s in raw.splitlines() if 'HTTP Request:' in s and 'fhsc.com.vn' in s]);OUT.joinpath('api/hpg-live.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k not in ['trace','job']},ensure_ascii=False))
