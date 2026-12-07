"""Offline browser interaction checks: delayed responses, navigation, retry, single-flight."""
import os,sys,tempfile,threading,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/ui.db'
 from app import create_app
 server=make_server('127.0.0.1',0,create_app(),threaded=True)
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page();errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
   pending=[];counts={'ACB':0,'HPG':0}
   def handle(route):
    symbol='ACB' if '/ACB?' in route.request.url else 'HPG'
    if 'scope=technical' in route.request.url:
     route.fulfill(json={'success':True,'symbol':symbol,'scope':'technical','technical':{'last_price':20,'indicators':{},'market_source':'test fixture'},'chart':[{'date':'2026-11-20','open':19,'high':21,'low':18,'close':20,'volume':100}],'errors':{}})
    else:
     counts[symbol]+=1;pending.append(route)
   page.route('**/api/analysis-data/**',handle)
   page.route('**/api/ai/sentiment/predict',lambda r:r.fulfill(json={'label':'positive','label_vi':'Tích cực','positive_prob':.9,'neutral_prob':.08,'negative_prob':.02}))
   base=f'http://127.0.0.1:{server.server_port}'
   page.goto(base+'/analysis/ACB');page.locator('[data-tab="technical"]').click();page.locator('.ohlcv-chart').wait_for()
   page.wait_for_timeout(150);assert counts['ACB']==1
   page.locator('[data-tab="fundamental"]').click();page.locator('.finance-loading').wait_for()
   page.locator('[data-tab="fundamental"]').click();page.locator('[data-tab="fundamental"]').click()
   page.wait_for_timeout(100);assert counts['ACB']==1
   page.locator('#analysisSymbolInput').fill('ACB');page.locator('#analysisSymbolForm button').click()
   page.wait_for_timeout(100);assert counts['ACB']==1
   page.locator('#manualSentiment summary').click()
   page.locator('#sentimentText').fill('Tin kiểm thử độc lập')
   page.locator('#sentimentSubmit').click()
   page.wait_for_function("document.querySelector('#sentimentStatus').textContent==='Đã phân tích xong.'")
   assert counts['ACB']==1
   assert page.locator('#sentimentResult strong').inner_text()=='Tích cực'
   old=pending.pop()
   page.locator('#analysisSymbolInput').fill('HPG');page.locator('#analysisSymbolForm button').click()
   page.locator('[data-tab="technical"]').click();page.locator('.ohlcv-chart').wait_for()
   try:old.fulfill(json={'success':True,'symbol':'ACB','fundamental':{'score':{'summary_vi':'STALE ACB RESPONSE'}}})
   except Exception:pass # Browser cancelled this old navigation's request.
   assert 'HPG' in page.locator('.ohlcv-chart').get_attribute('aria-label')
   assert 'STALE ACB RESPONSE' not in page.locator('body').inner_text()
   page.locator('[data-tab="fundamental"]').click();page.locator('.finance-loading').wait_for()
   page.wait_for_timeout(100);pending.pop().fulfill(status=503,json={'error':'Controlled financial error'})
   page.get_by_text('Thử tải lại tài chính',exact=True).wait_for()
   page.locator('[data-tab="technical"]').click();assert page.locator('.ohlcv-chart').is_visible()
   page.locator('[data-tab="fundamental"]').click();page.wait_for_timeout(100)
   assert counts['HPG']==1
   page.get_by_text('Thử tải lại tài chính',exact=True).click();page.wait_for_timeout(100)
   assert counts['HPG']==2 # Reopen after error retries, while active requests are deduplicated.
   pending.pop().fulfill(json={'success':True,'symbol':'HPG','technical':{'last_price':20,'indicators':{}},'chart':[{'date':'2026-11-20','open':19,'high':21,'low':18,'close':20,'volume':100}],'errors':{'fundamental':'Controlled partial financial error'}})
   page.get_by_text('Thử tải lại tài chính',exact=True).wait_for()
   page.get_by_text('Thử tải lại tài chính',exact=True).click();page.wait_for_timeout(100)
   assert counts['HPG']==3
   pending.pop().fulfill(status=503,json={'error':'Controlled retry error'})
   assert not errors,errors
   print('PASS: automatic finance after chart, finance-only error, repeated-tab deduplication, ACB->HPG stale response isolation, chart survives finance failure')
   browser.close()
 finally:server.shutdown();thread.join(timeout=5)
