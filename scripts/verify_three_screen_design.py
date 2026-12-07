"""Three-screen UI regression on identical stored payloads; no production writes."""
import sys,json,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/verification/three-screen-design';OUT.mkdir(parents=True,exist_ok=True)
phase=sys.argv[1] if len(sys.argv)>1 else 'before';base='http://127.0.0.1:5011'
paths=['/api/dashboard/summary','/api/portfolio','/api/watchlist','/api/monitor/VNINDEX/history?limit=30','/api/portfolio/news','/api/screener/latest']
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);context=browser.new_context();page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 if phase=='before':
  source={}
  for path in paths:
   response=context.request.get(base+path,timeout=60000);source[path]={'status':response.status,'body':response.json()}
  (OUT/'responses.json').write_text(json.dumps(source,ensure_ascii=False,indent=2),encoding='utf-8')
  names=['templates/dashboard.html','templates/screener.html','templates/stock_analysis.html','static/css/dashboard_overview.css','static/css/screener_page.css','static/js/dashboard_page.js','static/js/analysis_page.js']
  for name in names:
   dest=OUT/'source-before'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
  hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for parent in ['templates','static','routes','services','config','agent','ai'] for p in (ROOT/parent).rglob('*') if p.is_file() and '__pycache__' not in str(p)}
  (OUT/'hashes-before.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
 else:source=json.loads((OUT/'responses.json').read_text(encoding='utf-8'))
 for path,data in source.items():page.route(base+path,lambda r,_request=None,d=data:r.fulfill(status=d['status'],json=d['body']))
 page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
 calls=[]
 def analysis(route):
  symbol=route.request.url.split('/api/analysis-data/')[1].split('?')[0]
  file=ROOT/f'docs/verification/finance-browser-payload-{symbol}.json'
  data=json.loads(file.read_text(encoding='utf-8'));calls.append(route.request.url)
  if 'scope=technical' in route.request.url:data.update(scope='technical',fundamental=None,scoring=None)
  route.fulfill(json=data)
 page.route('**/api/analysis-data/**',analysis)
 measurements=[]
 for width in [1440,1024,390]:
  page.set_viewport_size({'width':width,'height':900})
  for label,path in [('dashboard','/'),('screener','/screener'),('analysis','/analysis/ACB')]:
   page.goto(base+path,wait_until='networkidle')
   if label=='analysis':page.wait_for_function("document.querySelector('#scoreStrip').textContent.includes('65')")
   page.screenshot(path=str(OUT/f'{phase}-{label}-{width}.png'),full_page=True)
   page.screenshot(path=str(OUT/f'{phase}-{label}-{width}-viewport.png'))
   m=page.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,firstRow:document.querySelector('#screeningBody tr')?.getBoundingClientRect().toJSON(),score:document.querySelector('#scoreStrip')?.getBoundingClientRect().toJSON()})""");m.update(page=label);measurements.append(m)
   if phase=='after':
    assert m['scroll']<=width+1,m
    if label=='dashboard':
     assert page.locator('#vnindexValue').bounding_box()['y']<900
     assert page.locator('[data-total="pnl"]').bounding_box()['y']<900 if width>=1024 else True
     if width>=1024:
      assert page.locator('#recentRecommendations .signal-card').evaluate_all('cards=>cards.every(card=>[...card.children].every(child=>child.getBoundingClientRect().bottom<=card.getBoundingClientRect().bottom+1))')
     page.locator('#recentRecommendations').screenshot(path=str(OUT/f'after-signals-{width}.png'))
    if label=='screener' and width==1440:assert m['firstRow']['bottom']<900,m
    if label=='analysis':
     assert page.locator('#analysisQuote').bounding_box()['y']<m['score']['y']
     initial_calls=len(calls)
     ratios=page.locator('.overview-ratios .data-cell').evaluate_all('els=>els.map(e=>e.getBoundingClientRect().y)');assert len(set(ratios))==1
     assert page.locator('#analysisQuote .instrument-price').inner_text()=='19,60'
     assert page.locator('#analysisQuote time').get_attribute('datetime')=='2026-11-20'
     for tab in ['overview','technical','fundamental','monitor','ai']:
      page.locator('[data-tab="'+tab+'"]').click();assert page.locator('#tab-'+tab).is_visible()
     assert len(calls)==initial_calls
     page.locator('[data-tab="technical"]').click();assert page.locator('#tab-technical .ohlcv-chart').count()==1
     page.locator('#tab-technical').screenshot(path=str(OUT/f'after-technical-{width}.png'))
    page.locator('#chatBubble').click();assert page.locator('#chatPanel').is_visible();page.locator('#chatClose').click()
 if phase=='after':
  page.set_viewport_size({'width':1440,'height':900});page.goto(base+'/screener',wait_until='networkidle')
  page.locator('.advanced-filters summary').click();page.locator('#filterFinalMin').fill('10');page.locator('.advanced-filters summary').click();page.locator('.advanced-filters summary').click();assert page.locator('#filterFinalMin').input_value()=='10';page.locator('#resetScreenerFilters').click()
  screening={'success':True,'source':'UI test only','generated_at':'2026-11-20T16:00:00+07:00','data':[{'symbol':'ACB','rank':1,'final_score':65,'eligible':True},{'symbol':'HPG','rank':2,'final_score':77,'eligible':True}]}
  page.route('**/api/screener/run',lambda r:r.fulfill(json=screening))
  page.locator('#screenerSymbolInput').fill('ACB');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled")
  assert page.locator('#screeningBody tr').count()>=2
  page.locator('#screenerSortSelect').select_option('symbol');first=page.locator('#screeningBody tr').first.inner_text();page.locator('#screenerSortDirection').click();assert page.locator('#screeningBody tr').first.inner_text()!=first
  page.locator('#globalSymbol').fill('acb');page.locator('#globalSearch button').click();page.wait_for_url('**/analysis/ACB');page.wait_for_function("document.querySelector('#scoreStrip').textContent.includes('65')")
  assert sum('scope=technical' in url for url in calls)>=4
  allowed={'templates/dashboard.html','templates/screener.html','templates/stock_analysis.html','static/css/dashboard_overview.css','static/css/screener_page.css','static/js/dashboard_page.js','static/js/analysis_page.js'}
  hashes=json.loads((OUT/'hashes-before.json').read_text());changed=[name for name,digest in hashes.items() if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest];assert set(changed)<=allowed,changed
  print('Changed existing runtime files:',changed)
 assert not errors,errors
 (OUT/f'{phase}-measurements.json').write_text(json.dumps(measurements,indent=2),encoding='utf-8')
 print('PASS',phase,'9 page/width views',measurements);browser.close()
