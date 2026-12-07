"""Optional browser regression: install playwright separately, run with Edge.
All user mutations use a temporary SQLite DB. Fixtures are browser-only test data.
"""
import os,sys,tempfile,threading,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

def main():
 with tempfile.TemporaryDirectory() as tmp:
  os.environ['STOCK_ANALYZE_DB']=str(Path(tmp)/'qa.db')
  from app import create_app
  app=create_app()
  import logging
  logging.getLogger('werkzeug').setLevel(logging.ERROR)
  server=make_server('127.0.0.1',0,app,threaded=True)
  thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  base=f'http://127.0.0.1:{server.server_port}';errors=[]
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/api/agent/status',lambda route:route.fulfill(json={'online':False}))
    for width,height in [(1920,1080),(1440,900),(1366,768),(1024,768),(768,1024),(390,844)]:
     page.set_viewport_size({'width':width,'height':height})
     for route in ['/','/screener','/analysis','/watchlist','/portfolio','/ai-reports','/settings']:
      page.goto(base+route);page.wait_for_load_state('networkidle')
      assert page.locator('h1').count()==1,route
      page.evaluate('window.scrollTo(0,document.body.scrollHeight)')
      assert page.locator('.workspace-header').bounding_box()['y']==0
      page.evaluate('window.scrollTo(0,0)')
      assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(route,width,'horizontal overflow')
     if width==390:
      page.locator('#navToggle').click();assert page.locator('#sidebar').is_visible();page.keyboard.press('Escape')
    # Controlled API responses exercise frontend filtering/sorting/run bindings.
    screening={'success':True,'source':'web_screener','generated_at':'2026-09-10T18:29:31+07:00','data':[{'symbol':'ACB','rank':1,'final_score':80,'eligible':True},{'symbol':'HPG','rank':2,'final_score':40,'eligible':True}]}
    page.route('**/api/screener/latest',lambda r:r.fulfill(json=screening))
    page.route('**/api/screener/run',lambda r:r.fulfill(json=screening))
    page.goto(base+'/screener');page.wait_for_load_state('networkidle')
    page.locator('.advanced-filters summary').click()
    page.locator('#filterFinalMin').fill('60');assert page.locator('#screeningBody tr').count()==1
    page.locator('#resetScreenerFilters').click();assert page.locator('#screeningBody tr').count()==2
    page.locator('#screenerSortSelect').select_option('symbol')
    first_symbol=page.locator('#screeningBody tr').first.locator('.ticker-link').inner_text().strip()
    page.locator('#screenerSortDirection').click()
    assert page.locator('#screeningBody tr').first.locator('.ticker-link').inner_text().strip()!=first_symbol
    page.locator('#screenerSymbolInput').fill('ACB');page.locator('#runScreening').click()
    page.wait_for_function("!document.querySelector('#runScreening').disabled")
    assert page.locator('#screenerChips').inner_text().strip()==''
    for width,height in [(1920,1080),(1440,900),(1366,768),(1024,768),(768,1024),(390,844)]:
     page.set_viewport_size({'width':width,'height':height})
     page.locator('#chatBubble').click()
     box=page.locator('#chatPanel').bounding_box()
     assert box['x']>=0 and box['y']>=0 and box['x']+box['width']<=width and box['y']+box['height']<=height
     page.locator('#chatClose').click()
    page.set_viewport_size({'width':1440,'height':1000});page.goto(base+'/portfolio')
    page.locator('#holdingSymbol').fill('FPT');page.locator('#holdingQty').fill('10');page.locator('#holdingAvg').fill('50');page.locator('#holdingForm button').click()
    page.wait_for_function("document.querySelector('#portfolioBody').textContent.includes('FPT')")
    page.locator('[data-edit]').click();page.locator('#holdingQty').fill('20');page.locator('#holdingForm button').click();page.wait_for_timeout(300)
    assert page.request.get(base+'/api/portfolio').json()['data'][0]['quantity']==20
    page.locator('[data-remove]').click();page.wait_for_timeout(300);assert page.request.get(base+'/api/portfolio').json()['data']==[]
    page.goto(base+'/watchlist');page.locator('#watchSymbol').fill('FPT');page.locator('#watchAddForm button').click();page.wait_for_function("document.querySelector('#watchBody').textContent.includes('FPT')")
    page.locator('[data-remove]').click();page.wait_for_timeout(300);assert page.request.get(base+'/api/watchlist').json()['data']==[]
    page.route('**/api/chat',lambda r:r.fulfill(json={'success':True,'answer':'## Test response\n**Safe** <script>window.injected=true</script>\n- Evidence','sources':[{'title':'Test','url':'javascript:alert(1)'},{'title':'Source','url':'https://example.com'}]}))
    page.locator('#chatBubble').click();page.locator('#chatInput').fill('Explain');page.locator('#chatForm button').click();page.wait_for_function("document.querySelector('#chatMessages').textContent.includes('Test response')")
    assert page.locator('#chatMessages h3').count()==1
    assert not page.evaluate('Boolean(window.injected)')
    assert page.locator('#chatMessages a').count()==1
    page.route('**/api/analysis-data/FPT*',lambda r:r.fulfill(json={'success':True,'symbol':'FPT','technical':{'last_price':100,'last_date':'2026-01-05','indicators':{},'signals':{},'trend':'SIDEWAY'},'fundamental':{'ratios':[],'income':[],'balance':{},'score':{}},'scoring':{'final_score':60,'grade':'C','components':{}},'chart':[{'date':'2026-01-02','close':99},{'date':'2026-01-05','close':100}],'monitor':None,'errors':{}}))
    page.goto(base+'/analysis/FPT');page.wait_for_load_state('networkidle')
    for tab in ['overview','technical','fundamental','monitor','ai']:
     page.locator('[data-tab="'+tab+'"]').click()
     assert page.locator('#tab-'+tab).is_visible()
    page.route('**/api/analysis/FPT?type=full',lambda r:r.fulfill(json={'comprehensive_analysis':'## Analysis fixture\nBackend contract test.'}))
    page.locator('#runAI').click();page.wait_for_function("document.querySelector('#aiOut').textContent.includes('Analysis fixture')")
    assert page.locator('#aiOut h3').count()==1
    page.goto(base+'/portfolio')
    page.route('**/api/portfolio/overview',lambda r:r.fulfill(json={'llm_overview':'## Portfolio fixture\nContract verified.'}))
    page.locator('#portfolioAI').click();page.wait_for_function("document.querySelector('#portfolioAIResult').textContent.includes('Portfolio fixture')")
    # Only browser-test fixtures: news card security, original link and Ask AI context.
    page.route('**/api/portfolio/news',lambda r:r.fulfill(json={'available':True,'sentiment_status':{'available':True},'distribution':{'negative':1},'alerts':[],'data':[{'id':91,'symbol':'HPG','title':'News fixture <script>window.injected=true</script>','source':'Test fixture','published_at':'2026-11-20T08:00:00+07:00','label':'negative','impact_score':88,'severity':'CRITICAL','url':'https://example.com/original'}]}))
    page.goto(base+'/portfolio');page.wait_for_load_state('networkidle')
    original=page.locator('#portfolioNews a')
    assert original.get_attribute('href')=='https://example.com/original'
    assert original.get_attribute('rel')=='noopener noreferrer'
    page.locator('#portfolioNews button').click()
    assert page.locator('#chatPanel').is_visible()
    with page.expect_request('**/api/chat') as request:
     page.locator('#chatForm button').click()
    assert request.value.post_data_json['news_id']==91
    assert not page.evaluate('Boolean(window.injected)')
    page.goto(base+'/');page.wait_for_load_state('networkidle')
    output=Path(os.getenv('TEMP',tmp))/'ai-stock-dashboard-desktop.png';page.screenshot(path=str(output),full_page=True)
    print('Screenshot:',output)
    assert not errors,errors
    print('PASS: 42 responsive route views, Portfolio CRUD, Watchlist CRUD, safe AI Markdown/citations, no page JS errors')
    browser.close()
  finally:server.shutdown();thread.join(timeout=5)
if __name__=='__main__':main()
