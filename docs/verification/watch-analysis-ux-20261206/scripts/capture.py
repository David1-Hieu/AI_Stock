import os,sys,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path.cwd();OUT=ROOT/'docs/verification/watch-analysis-ux-20261206';BASE='http://127.0.0.1:5000';watch=json.loads((OUT/'api/watch-live.json').read_text(encoding='utf-8'));state=json.loads((OUT/'api/pvd-state-live.json').read_text(encoding='utf-8'));job=state['job']['id'];phase=sys.argv[1] if len(sys.argv)>1 else 'before';results=[]
import requests as http
for attempt in range(60):
 try:http.get(BASE+'/api/diagnostics/runtime',timeout=1).raise_for_status();break
 except Exception:time.sleep(.3)
with sync_playwright() as p:
 browser=p.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 for width,height in [(1440,900),(390,844)]:
  context=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=1);page=context.new_page();errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append({'method':r.method,'url':r.url}) if '/api/' in r.url else None)
  page.route('**/api/watchlist',lambda route:route.fulfill(json=watch) if route.request.method=='GET' else route.continue_())
  page.route('**/api/analysis-state/PVD?*',lambda route:route.fulfill(json=state))
  page.route('**/api/analysis-jobs/'+job+'*',lambda route:route.fulfill(json=state))
  page.goto(BASE+'/watchlist');page.locator('#watchBody tr').first.wait_for();page.wait_for_timeout(800);page.screenshot(path=str(OUT/f'images/{phase}-watch-{width}.png'))
  geometry=page.evaluate("""()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,scrollbar:Array.from(document.querySelectorAll('.sidebar,.table-wrap')).map(e=>({cls:e.className,clientHeight:e.clientHeight,scrollHeight:e.scrollHeight,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,overflowX:getComputedStyle(e).overflowX,overflowY:getComputedStyle(e).overflowY}))})""")
  page.locator('a.ticker-link',has_text='PVD').click();page.wait_for_selector('#tab-overview .data-cell');page.wait_for_timeout(500);page.screenshot(path=str(OUT/f'images/{phase}-analysis-{width}.png'));page.locator('[data-tab="monitor"]').click();page.evaluate('window.scrollTo(0,360)');page.wait_for_timeout(150);page.screenshot(path=str(OUT/f'images/{phase}-monitor-{width}.png'));results.append({'width':width,'geometry':geometry,'errors':errors,'job_posts':sum(r['method']=='POST' and r['url'].endswith('/api/analysis-jobs') for r in requests),'job_id':job,'kind':'Main Flask HTML/JS; frozen real watchlist and saved PVD job payload for identical before/after data; no sample prices.'});context.close()
 browser.close()
(OUT/f'api/{phase}-browser.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print(results,flush=True)
