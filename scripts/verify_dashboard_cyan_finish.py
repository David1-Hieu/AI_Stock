"""Measure rendered dashboard colors/layout in Flask and standalone export."""
import json,sys,threading,functools,tempfile,os
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'docs/verification/cyan-finish';OUT.mkdir(parents=True,exist_ok=True)
phase=sys.argv[1];source=json.loads((ROOT/'docs/verification/three-screen-design/responses.json').read_text(encoding='utf-8'))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/ui.db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
 class Handler(SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
 static=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT/'netlify-preview')));threading.Thread(target=static.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);results=[]
   for mode,port in [('flask',server.server_port),('static',static.server_port)]:
    page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    if mode=='flask':
     for path,d in source.items():page.route('**'+path,lambda r,_request=None,d=d:r.fulfill(status=d['status'],json=d['body']))
     page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
    for width in [1440,1024,390]:
     page.set_viewport_size({'width':width,'height':900});page.goto(f'http://127.0.0.1:{port}/',wait_until='networkidle')
     page.wait_for_selector('.market-series');page.screenshot(path=str(OUT/f'{phase}-{mode}-{width}.png'))
     if width==390:
      page.screenshot(path=str(OUT/f'{phase}-{mode}-390-full.png'),full_page=True)
      page.locator('.dashboard-research').screenshot(path=str(OUT/f'{phase}-{mode}-390-tables.png'))
     m=page.evaluate("""()=>{const css=s=>getComputedStyle(document.querySelector(s)),rect=s=>document.querySelector(s).getBoundingClientRect().toJSON();return {width:innerWidth,scroll:document.documentElement.scrollWidth,activeBackground:css('.nav-group a.active').backgroundColor,activeBar:css('.nav-group a.active').boxShadow,activeWeight:css('.nav-group a.active').fontWeight,icon:css('.nav-group a.active .nav-icon').color,line:css('.market-series').stroke,groupSize:css('.nav-group p').fontSize,separator:css('.nav-group:nth-child(2)').borderTop,stocks:rect('.dashboard-stocks'),signals:rect('.dashboard-signals'),content:rect('.dashboard-research')}}""");m['mode']=mode;results.append(m)
     if phase=='after':
      assert m['scroll']<=width+1,m
      assert m['line']==m['icon']=='rgb(82, 215, 234)',m
      assert m['activeBackground']=='rgb(20, 60, 71)',m
      assert '3px' in m['activeBar'] and '82, 215, 234' in m['activeBar'],m
      assert page.locator('.nav-group').count()==4
      if width==1440:
       assert abs(m['stocks']['y']-m['signals']['y'])<1,m
       assert abs(m['stocks']['width']/(m['stocks']['width']+m['signals']['width'])-.55)<.01,m
      if width==390:assert m['signals']['y']>=m['stocks']['bottom'],m
    # Hash selection still selects just the news item.
    page.goto(f'http://127.0.0.1:{port}/portfolio'+('/' if mode=='static' else '')+'#newsMonitor',wait_until='networkidle')
    assert page.locator('.nav-group a.active').count()==1
    assert page.locator('.nav-group a.active').get_attribute('href')=='/portfolio#newsMonitor'
    assert not errors,errors;page.close()
   (OUT/f'{phase}-measurements.json').write_text(json.dumps(results,indent=2),encoding='utf-8');browser.close();print('PASS',phase)
 finally:server.shutdown();static.shutdown()
