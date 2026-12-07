import json,time,requests,sqlite3
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path.cwd();OUT=ROOT/'docs/verification/watch-analysis-ux-20261206';BASE='http://127.0.0.1:5000';results=[]
for _ in range(80):
 try:runtime=requests.get(BASE+'/api/diagnostics/runtime',timeout=1).json();break
 except Exception:time.sleep(.3)
with sqlite3.connect(ROOT/'data/stock_analyze.db') as c:count_before=c.execute('select count(*) from analysis_jobs').fetchone()[0]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 for width,height in [(1440,900),(390,844)]:
  ctx=b.new_context(viewport={'width':width,'height':height});p=ctx.new_page();errors=[];posts=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:posts.append(r.url) if r.method=='POST' and r.url.endswith('/api/analysis-jobs') else None)
  p.goto(BASE+'/watchlist',wait_until='domcontentloaded');p.locator('#watchBody a.ticker-link').first.wait_for();p.locator('#watchFilter').fill('PVD');p.locator('#watchSort').select_option('score');p.locator('a.ticker-link',has_text='PVD').click();p.locator('#analysisQuote .instrument-price').wait_for();p.locator('[data-tab="monitor"]').click();p.locator('#tab-monitor').wait_for(state='visible');p.wait_for_timeout(300);assert p.url.endswith('#monitor');job=p.url.split('job=')[-1].split('&')[0].split('#')[0];text=p.locator('#tab-monitor').inner_text();assert '+26,0 điểm' in text and '63,4' in text
  p.locator('.analysis-back-link').click();p.locator('#watchBody a.ticker-link').first.wait_for();assert p.locator('#watchFilter').input_value()=='PVD' and p.locator('#watchSort').input_value()=='score';assert not posts and not errors
  results.append({'width':width,'source':'Actual main Flask endpoints, no request replay or injected data','job':job,'monitor':text,'analysis_job_posts':0,'console_errors':errors,'filter_restored':True,'sort_restored':True});ctx.close()
 b.close()
with sqlite3.connect(ROOT/'data/stock_analyze.db') as c:count_after=c.execute('select count(*) from analysis_jobs').fetchone()[0]
assert count_before==count_after
(OUT/'api/main-live-final.json').write_text(json.dumps({'runtime':runtime,'analysis_job_count_before':count_before,'analysis_job_count_after':count_after,'cases':results},ensure_ascii=False,indent=2),encoding='utf-8');print('Live main flow PASS',runtime['pid'],len(results),'job count',count_before,count_after,flush=True)
