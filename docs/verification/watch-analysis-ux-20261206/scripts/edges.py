import sys,json,time,copy,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path.cwd();OUT=ROOT/'docs/verification/watch-analysis-ux-20261206';BASE='http://127.0.0.1:5012';watch=json.loads((OUT/'api/watch-live.json').read_text(encoding='utf-8'));pvd=json.loads((OUT/'api/pvd-state-live.json').read_text(encoding='utf-8'));report=json.loads((OUT/'api/acceptance.json').read_text(encoding='utf-8'))
for _ in range(60):
 try:requests.get(BASE+'/api/diagnostics/runtime',timeout=1).raise_for_status();break
 except Exception:time.sleep(.3)
def add(name,**data):report.append({'case':name,'passed':True,**data});(OUT/'api/acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(name,flush=True)
def bind(page,payload=watch):page.route('**/api/watchlist',lambda route:route.fulfill(json=payload) if route.request.method=='GET' else route.continue_())
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True)
 # Exact renderer edge states, no recomputation or fabricated production history.
 for name,mutate,expected in [('zero',lambda m:m.update(technical_score_change=0,technical_score_start=50,technical_score_end=50,signal_status='no_trigger',system_action=None),'0,0 điểm'),('missing',lambda m:m.update(technical_score_change=None,technical_score_start=None,signal_status='not_run',system_action=None),'Chưa đủ điểm'),('failed',lambda m:m.update(signal_status='failed',system_action=None),'Sinh tín hiệu gặp lỗi')]:
  fixture=copy.deepcopy(pvd);mutate(fixture['result']['monitor']);ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();page.route('**/api/analysis-jobs/'+pvd['job']['id']+'*',lambda r:r.fulfill(json=fixture));page.goto(BASE+'/analysis/PVD?job='+pvd['job']['id']+'#monitor');page.locator('#tab-monitor').wait_for(state='visible');page.wait_for_function('(s)=>document.querySelector("#tab-monitor").textContent.includes(s)',arg=expected);text=page.locator('#tab-monitor').inner_text()
  if name=='zero':assert 'Không có tín hiệu kích hoạt' in text
  if name=='missing':assert 'Thiếu điểm đầu kỳ 23/11/2026' in text and 'Chưa chạy bộ quy tắc' in text
  add('QA monitor '+name,expected=expected,source='Controlled monitor payload replay only');ctx.close()
 browser.close()
print('Acceptance complete',len(report),flush=True)
