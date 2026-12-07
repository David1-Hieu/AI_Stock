"""Dashboard screenshots and interaction checks; stored data remains untouched.
Before uses actual GET responses. After replays those exact responses in the browser.
POST monitor is intercepted for the interaction test only.
"""
import sys,json,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/dashboard-unslop';OUT.mkdir(parents=True,exist_ok=True)
phase=sys.argv[1] if len(sys.argv)>1 else 'before'
base='http://127.0.0.1:5011'
paths=['/api/dashboard/summary','/api/portfolio','/api/watchlist','/api/monitor/VNINDEX/history?limit=30','/api/portfolio/news']
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True)
 context=browser.new_context();page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 responses={}
 if phase=='before':
  def record(response):
   from urllib.parse import urlsplit
   url=urlsplit(response.url);key=url.path+('?' + url.query if url.query else '')
   if key in paths:
    try:responses[key]={'status':response.status,'body':response.json()}
    except Exception:pass
  page.on('response',record)
 else:
  responses=json.loads((OUT/'responses.json').read_text(encoding='utf-8'))
  for path,data in responses.items():page.route(base+path,lambda r,_request=None,d=data:r.fulfill(status=d['status'],json=d['body']))
 page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
 measurements=[]
 for width in [1440,390]:
  page.set_viewport_size({'width':width,'height':900 if width==1440 else 844})
  page.goto(base,wait_until='networkidle',timeout=60000)
  page.wait_for_function("document.querySelector('#marketChart svg, #marketChart .empty-state') && document.querySelector('#vnindexValue').textContent !== '—'",timeout=20000)
  page.screenshot(path=str(OUT/f'{phase}-{width}.png'),full_page=True)
  page.screenshot(path=str(OUT/f'{phase}-{width}-viewport.png'))
  m=page.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,chart:document.querySelector('#marketChart').getBoundingClientRect().toJSON(),signals:document.querySelector('#recentRecommendations').getBoundingClientRect().toJSON(),stockRows:document.querySelectorAll('#topStocks tbody tr').length,signalRows:document.querySelectorAll('#recentRecommendations .signal-card').length})""")
  measurements.append(m)
  assert m['scroll']<=width+1,m
  assert page.locator('.nav-group a[href="/portfolio#newsMonitor"]').count()==1
  assert page.locator('#marketChart svg').count()==1
  if phase=='after':
   source=responses['/api/monitor/VNINDEX/history?limit=30']['body']['data']
   assert page.locator('#marketChart circle').count()==len([r for r in source if r.get('close') is not None])
   assert page.locator('.table-wrap').first.evaluate('e=>e.scrollWidth>=e.clientWidth')
  if phase=='after':
   page.locator('#chatBubble').click();assert page.locator('#chatPanel').is_visible();page.locator('#chatClose').click()
   if width==390:
    page.locator('#navToggle').click();assert page.locator('#sidebar').is_visible();page.keyboard.press('Escape');assert page.locator('#navToggle').get_attribute('aria-expanded')=='false'
   # Keyboard focus exists, table overflow stays local.
   page.keyboard.press('Tab');page.locator('#globalSymbol').focus();assert page.locator('#globalSymbol').evaluate("e=>getComputedStyle(e).outlineStyle !== 'none'")
 if phase=='before':
  assert all(p in responses for p in paths),list(responses)
  (OUT/'responses.json').write_text(json.dumps(responses,ensure_ascii=False,indent=2),encoding='utf-8')
  baseline={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for parent in ['templates','static','routes','services','config'] for p in (ROOT/parent).rglob('*') if p.is_file() and '__pycache__' not in str(p)}
  (OUT/'file-hashes-before.json').write_text(json.dumps(baseline,indent=2),encoding='utf-8')
 else:
  # A successful UI update is simulated only here, never sent to backend.
  requests=[];page.route('**/api/monitor/run',lambda r:(requests.append(r.request.method),r.fulfill(json={'success':True})))
  page.locator('#runMonitor').click();page.wait_for_function("!document.querySelector('#runMonitor').disabled")
  assert requests==['POST'],requests
  assert page.locator('#toast').inner_text()=='Đã cập nhật dữ liệu cuối phiên.'
  page.route('**/api/monitor/VNINDEX/history*',lambda r:r.fulfill(json={'data':[]}))
  page.goto(base,wait_until='networkidle');assert page.locator('#marketChart .empty-state').count()==1;assert page.locator('#marketChart svg').count()==0
  page.route('**/api/monitor/VNINDEX/history*',lambda r:r.fulfill(status=503,json={'error':'UI test failure'}))
  page.goto(base,wait_until='networkidle');assert page.locator('#marketChart .empty-state button').inner_text()=='Thử lại'
  page.route('**/api/monitor/VNINDEX/history*',lambda r:r.fulfill(json=responses['/api/monitor/VNINDEX/history?limit=30']['body']))
  page.locator('#marketChart .empty-state button').click();page.wait_for_selector('#marketChart svg')
  page.route('**/analysis/HPG',lambda r:r.fulfill(body='<h1>Search navigation checked</h1>'))
  page.locator('#globalSymbol').fill('hpg');page.locator('#globalSearch button').click();page.wait_for_url('**/analysis/HPG')
  baseline=json.loads((OUT/'file-hashes-before.json').read_text())
  changed=[name.replace(chr(92),'/') for name,digest in baseline.items() if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest]
  assert set(changed)<= {'templates/dashboard.html','templates/base.html','static/js/dashboard_page.js'},changed
  print('Changed existing runtime files:',changed)
 assert not errors,errors
 (OUT/f'{phase}-measurements.json').write_text(json.dumps(measurements,indent=2),encoding='utf-8')
 print('PASS',phase,measurements)
 browser.close()
