"""Visual QA on temporary DB with browser-only fixtures; never modifies user data."""
import os,sys,json,tempfile,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
phase=sys.argv[1] if len(sys.argv)>1 else 'after'
out=ROOT/'docs/verification/design-refresh'/phase;out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/qa.db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   page.route('**/api/portfolio/news',lambda r:r.fulfill(json={'available':True,'sentiment_status':{'available':True},'data':[{'id':1,'symbol':'HPG','source':'Dữ liệu kiểm thử','title':'Kết quả kinh doanh và kế hoạch đầu tư của doanh nghiệp','published_at':'2026-11-20T08:00:00+07:00','label':'neutral','impact_score':10,'severity':'LOW','url':'https://example.com'}],'alerts':[],'distribution':{'neutral':1}}))
   def analysis(route):
    data=json.loads((ROOT/'docs/verification/finance-browser-payload-HPG.json').read_text(encoding='utf-8'))
    if 'scope=technical' in route.request.url:data.update(scope='technical',fundamental=None,scoring=None)
    route.fulfill(json=data)
   page.route('**/api/analysis-data/**',analysis)
   page.route('**/api/screener/latest',lambda r:r.fulfill(json={'success':True,'source':'UI fixture','generated_at':'2026-11-20T10:00:00+07:00','data':[{'symbol':'HPG','rank':1,'final_score':77,'fundamental_score':77,'valuation_score':75,'technical_score':60,'risk_score':70,'eligible':True,'grade':'B'},{'symbol':'ACB','rank':2,'final_score':65,'fundamental_score':65,'eligible':True,'grade':'B'}]}))
   signals=[{'symbol':'HPG','analysis_date':'2026-11-20','confidence':'MEDIUM','payload':{'system_action':'WATCH','signals':['Theo dõi xu hướng giá và khối lượng.'],'risks':['Biến động ngắn hạn còn lớn.'],'return_5d':2.1,'relative_strength_vnindex':1.2}}]
   page.route('**/api/dashboard/summary',lambda r:r.fulfill(json={'success':True,'benchmarks':{'VNINDEX':{'close':1260.5,'trade_date':'2026-11-20'},'VN30':{'close':1330.2,'trade_date':'2026-11-20'}},'watchlist_count':2,'portfolio_count':0,'top_stocks':[{'symbol':'HPG','fundamental_score':77,'technical_score':60,'final_score':71,'grade':'B'},{'symbol':'ACB','fundamental_score':65,'technical_score':55,'final_score':62,'grade':'C'}],'recent_recommendations':signals,'screening_generated_at':'2026-11-20T16:00:00+07:00'}))
   page.route('**/api/recommendations/latest',lambda r:r.fulfill(json={'success':True,'data':signals}))
   page.route('**/api/monitor/VNINDEX/history*',lambda r:r.fulfill(json={'success':True,'data':[{'trade_date':f'2026-11-{i:02d}','close':1240+i+(i%4)*3} for i in range(2,21)]}))
   for width in [1440,1024,390]:
    page.set_viewport_size({'width':width,'height':960})
    for label,path in [('dashboard','/'),('screener','/screener'),('analysis','/analysis/HPG'),('watchlist','/watchlist'),('portfolio','/portfolio'),('reports','/ai-reports'),('news','/portfolio#newsMonitor'),('settings','/settings')]:
     page.goto(f'http://127.0.0.1:{server.server_port}'+path);page.wait_for_load_state('networkidle')
     assert page.locator('h1').count()==1
     overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth+1')
     if phase=='after':assert not overflow,(label,width,'page overflow')
     page.evaluate("(()=>{const p=document.createElement('p');p.textContent='Kiểm thử giao diện • database tạm • dữ liệu mô phỏng';p.style.cssText='font-size:12px;color:#a2b0c5';document.querySelector('main').prepend(p);})()")
     if label=='news':page.locator('#newsMonitor').scroll_into_view_if_needed()
     page.screenshot(path=str(out/f'{label}-{width}.png'),full_page=True)
     if label=='analysis' and phase=='after':
      for tab in ['technical','fundamental','overview','monitor','ai']:
       page.locator('[data-tab="'+tab+'"]').click();assert page.locator('#tab-'+tab).is_visible()
      page.locator('[data-tab="technical"]').click();page.locator('#tab-technical').screenshot(path=str(out/f'candles-{width}.png'))
   assert not errors,errors
   print('PASS',phase,'24 route/width views, screenshots, analysis tabs, no JavaScript errors');browser.close()
 finally:server.shutdown()
