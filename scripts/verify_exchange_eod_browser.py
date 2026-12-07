"""Two real run.ps1 workers on a shared isolated DB; public FHSC price reads."""
import json,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/exchange-eod';BASE='http://127.0.0.1:5007';errors=[]
runtime=[requests.get('http://127.0.0.1:'+str(port)+'/api/diagnostics/runtime',timeout=10).json() for port in (5007,5008)]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.on('pageerror',lambda e:errors.append(str(e)));p.goto(BASE+'/watchlist',wait_until='networkidle');p.wait_for_selector('button:has-text("Cập nhật cuối phiên")')
 before=requests.get(BASE+'/api/eod/status').json();target=before['data']['HPG']['data_date'];target_before=requests.get(BASE+'/api/eod/status?symbol=HPG&session_date='+target).json()['data']['HPG']
 with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda port:requests.post('http://127.0.0.1:'+str(port)+'/api/eod/refresh',json={},timeout=15).status_code,(5007,5008)))
 p.goto(BASE+'/ai-reports',wait_until='networkidle');deadline=time.monotonic()+150
 while time.monotonic()<deadline:
  state=requests.get(BASE+'/api/eod/status?symbol=HPG&session_date='+target,timeout=10).json();row=state['data'].get('HPG',{})
  if row.get('state') not in ('queued','running') and row.get('attempted_at')!=target_before.get('attempted_at'):break
  time.sleep(.7)
 p.goto(BASE+'/watchlist',wait_until='networkidle');p.wait_for_selector('.exchange-eod-row-status');p.screenshot(path=str(OUT/'watchlist-eod.png'),full_page=True);text=p.locator('.exchange-eod-row-status').inner_text();p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(200);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');p.screenshot(path=str(OUT/'watchlist-eod-mobile.png'),full_page=True);b.close()
logs=[(Path.home()/'AppData/Local/Temp'/name).read_text(encoding='utf8') for name in ('exchange-eod-verified.err.log','exchange-eod-verified-follower.err.log')]
summary={'mode':'real FHSC through two run.ps1 workers, shared QA SQLite; left browser page during work','runtime':runtime,'manual_statuses':responses,'before':before,'after':state,'ui_text':text,'js_errors':errors,'source_counts':[sum('HTTP Request:' in l and 'open-api.fhsc.com.vn/' in l for l in s.splitlines()) for s in logs],'leader_lines':[l for s in logs for l in s.splitlines() if 'EOD leader' in l],'fetch_lines':[l for s in logs for l in s.splitlines() if 'EOD price_fetch' in l]}
(OUT/'browser-live.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'runps1-source.txt').write_text('\n'.join(l for s in logs for l in s.splitlines() if 'HTTP Request:' in l or 'EOD ' in l),encoding='utf8');print(json.dumps({k:v for k,v in summary.items() if k not in ('runtime','before','after')},ensure_ascii=False));assert responses==[202,202];assert len(summary['leader_lines'])==1;assert not errors
