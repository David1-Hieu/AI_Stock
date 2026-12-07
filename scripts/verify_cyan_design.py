"""UI-only checks using recorded responses; never writes production data."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/cyan-design';OUT.mkdir(parents=True,exist_ok=True)
BASE='http://127.0.0.1:5011'
source=json.loads((ROOT/'docs/verification/three-screen-design/responses.json').read_text(encoding='utf-8'))
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page();errors=[];calls=[];measurements=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 for path,d in source.items():page.route('**'+path,lambda r,_request=None,d=d:r.fulfill(status=d['status'],json=d['body']))
 page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
 page.route('**/api/recommendations*',lambda r:r.fulfill(json={'success':True,'data':[]}))
 def analysis(route):
  symbol=route.request.url.split('/api/analysis-data/')[1].split('?')[0];d=json.loads((ROOT/f'docs/verification/finance-browser-payload-{symbol}.json').read_text(encoding='utf-8'));calls.append(route.request.url)
  if 'scope=technical' in route.request.url:d.update(scope='technical',fundamental=None,scoring=None)
  route.fulfill(json=d)
 page.route('**/api/analysis-data/**',analysis)
 for width in [1440,1024,390]:
  page.set_viewport_size({'width':width,'height':900})
  for label,path in [('dashboard','/'),('screener','/screener'),('analysis-empty','/analysis'),('analysis-ACB','/analysis/ACB'),('watchlist','/watchlist'),('portfolio','/portfolio'),('reports','/ai-reports'),('settings','/settings')]:
   page.goto(BASE+path,wait_until='networkidle')
   if label=='analysis-ACB':page.wait_for_function("document.querySelector('#scoreStrip').textContent.includes('65')")
   dims=page.evaluate("({width:innerWidth,scroll:document.documentElement.scrollWidth})");dims.update(page=label);measurements.append(dims)
   assert dims['scroll']<=width+1,dims
   if label in ['dashboard','analysis-empty','analysis-ACB','screener']:page.screenshot(path=str(OUT/f'after-{label}-{width}.png'),full_page=False)
   assert page.locator('.nav-group').count()==4
   assert page.locator('.nav-group a.active').count()==1
   if label=='analysis-empty':
    assert not page.locator('#scoreStrip').is_visible();assert not page.locator('.analysis-main-panel').is_visible()
   if label=='analysis-ACB':
    assert page.locator('#analysisQuote .instrument-price').inner_text()=='19,60'
    n=len(calls)
    for tab in ['technical','fundamental','monitor','ai','overview']:page.locator('[data-tab="'+tab+'"]').click()
    assert n==len(calls)
   if label=='screener' and width==1440:assert page.locator('#screeningBody tr').first.bounding_box()['y']<850
   page.locator('#chatBubble').click();assert page.locator('#chatPanel').is_visible();page.locator('#chatClose').click()
  if width==390:
   page.locator('#navToggle').click();assert page.locator('#sidebar').is_visible();page.keyboard.press('Escape');assert page.locator('#navToggle').evaluate('(e)=>e===document.activeElement')
   page.locator('#navToggle').click();page.locator('.nav-group a[href="/portfolio#newsMonitor"]').click();page.wait_for_url('**/portfolio#newsMonitor');assert not page.locator('#sidebar').evaluate("e=>e.classList.contains('is-open')")
   assert page.locator('.nav-group a.active').count()==1;assert page.locator('.nav-group a.active').get_attribute('href')=='/portfolio#newsMonitor'
 page.set_viewport_size({'width':1440,'height':900});page.goto(BASE+'/screener',wait_until='networkidle')
 page.locator('.advanced-filters summary').click();page.locator('#filterFinalMin').fill('10');page.locator('.advanced-filters summary').click();page.locator('.advanced-filters summary').click();assert page.locator('#filterFinalMin').input_value()=='10';page.locator('#resetScreenerFilters').click()
 page.route('**/api/screener/run',lambda r:r.fulfill(json={'success':True,'data':[{'symbol':'ACB','rank':1,'final_score':65,'eligible':True},{'symbol':'HPG','rank':2,'final_score':77,'eligible':True}]}))
 page.locator('#screenerSymbolInput').fill('ACB');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled");assert page.locator('#screeningBody tr').count()>=2
 page.locator('#screenerSortSelect').select_option('symbol');first=page.locator('#screeningBody tr').first.inner_text();page.locator('#screenerSortDirection').click();assert page.locator('#screeningBody tr').first.inner_text()!=first
 page.locator('#globalSymbol').fill('acb');page.locator('#globalSearch button').click();page.wait_for_url('**/analysis/ACB');page.wait_for_function("document.querySelector('#scoreStrip').textContent.includes('65')")
 page.goto(BASE+'/analysis/HPG',wait_until='networkidle');page.wait_for_function("document.querySelector('#scoreStrip').textContent.includes('77')")
 assert not errors,errors
 (OUT/'measurements.json').write_text(json.dumps(measurements,indent=2),encoding='utf-8');print('PASS: 24 responsive views, navigation, search, tabs, screener run/sort, Chat AI, ACB65/HPG77.');browser.close()
