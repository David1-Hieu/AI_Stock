import sys,os,threading,json,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/qa.db'
 from app import create_app
 app=create_app()
 import time,httpx
 from flask import g,request
 original_send=httpx.Client.send
 def measured_send(self,req,*args,**kwargs):
  result=original_send(self,req,*args,**kwargs)
  from flask import has_request_context
  if has_request_context() and req.url.host=='open-api.fhsc.com.vn':
   g.fhsc_count=getattr(g,'fhsc_count',0)+1
   if 'financial' in req.url.path:g.financial_count=getattr(g,'financial_count',0)+1
  return result
 httpx.Client.send=measured_send
 @app.before_request
 def begin_audit():
  g.audit_start=time.perf_counter();g.fhsc_count=0
 @app.after_request
 def end_audit(response):
  if request.path.startswith('/api/analysis-data/'):
   response.headers['X-FHSC-Requests']=str(g.fhsc_count)
   response.headers['X-FHSC-Financial-Requests']=str(getattr(g,'financial_count',0))
   response.headers['X-Analysis-Seconds']=str(round(time.perf_counter()-g.audit_start,3))
  return response
 server=make_server('127.0.0.1',0,app,threaded=True)
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True)
   page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   results=[]
   full_requests=[]
   page.on('request',lambda r:full_requests.append(r.url) if '/api/analysis-data/' in r.url and 'scope=' not in r.url else None)
   for symbol in sys.argv[1:] or ['ACB','HPG']:
    import fundamental
    fundamental._FINANCE_TABLE_CACHE.clear()
    from services.symbol_validation_service import validate_analysis_symbol
    assert validate_analysis_symbol(symbol)['valid']
    page.goto(f'http://127.0.0.1:{server.server_port}/analysis')
    page.locator('#analysisSymbolInput').fill(symbol)
    picked=time.perf_counter()
    with page.expect_response(lambda r:'/api/analysis-data/'+symbol+'?' in r.url and 'scope=' not in r.url,timeout=300000) as response:
     with page.expect_response(lambda r:'/api/analysis-data/'+symbol+'?' in r.url and 'scope=technical' in r.url,timeout=60000) as price_response:
      page.locator('#analysisSymbolForm button').click()
     page.locator('.ohlcv-chart').wait_for(state='attached',timeout=60000)
     chart_seconds=round(time.perf_counter()-picked,3)
     assert price_response.value.headers['x-fhsc-financial-requests']=='0'
     assert page.locator('#tab-overview').is_visible()
     page.wait_for_function("performance.getEntriesByName('analysis-finance-start').length===1")
     # Finance has started without ever opening its tab.
     assert not page.locator('#tab-fundamental').is_visible()
     assert sum('/'+symbol+'?' in url for url in full_requests)==1
    page.wait_for_function("performance.getEntriesByName('analysis-finance-ready').length===1",timeout=10000)
    finance_seconds=round(time.perf_counter()-picked,3)
    marks=page.evaluate("Object.fromEntries(['analysis-price-rendered','analysis-finance-start','analysis-finance-ready'].map(n=>[n,performance.getEntriesByName(n)[0].startTime]))")
    assert marks['analysis-price-rendered']<=marks['analysis-finance-start']<marks['analysis-finance-ready']
    data=response.value.json();(ROOT/f'docs/verification/finance-browser-payload-{symbol}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');assert response.value.status==200,data
    page.locator('[data-tab="fundamental"]').click()
    page.wait_for_timeout(300)
    assert sum('/'+symbol+'?' in url for url in full_requests)==1
    assert sum('/'+symbol+'?' in url for url in full_requests)==1,full_requests
    f=data['fundamental'];ratio=f.get('bank_metrics') if f.get('bank_metrics',{}).get('available') else f['ratios'][0]
    score=data['scoring']['components']['fundamental']['score']
    cells=page.locator('#tab-fundamental .data-cell')
    text=page.locator('#tab-fundamental').inner_text()
    # Compare using the exact display formatter used by the UI.
    for label,value,digits,suffix in [('P/E',ratio.get('pe'),2,''),('ROE',ratio.get('roe'),1,'%'),('Điểm cơ bản',score,0,'/100')]:
     expected='N/A' if value is None else page.evaluate('([v,d])=>Number(v).toLocaleString("vi-VN",{minimumFractionDigits:d,maximumFractionDigits:d})',[value,digits])+suffix
     assert expected in text,(symbol,label,expected,text[:800])
    if symbol=='ACB':
     checks=[]
     groups=[('bank_income',['toi','nii','pre_provision_profit','provision_expense','profit_before_tax','profit_after_tax_parent']),('bank_balance',['total_assets','customer_loans_gross','loan_loss_allowance','customer_deposits','total_liabilities','owners_equity','investment_securities','interbank_liabilities','issued_papers']),('bank_cash_flow',['operating_cash_flow','investing_cash_flow','financing_cash_flow_explicit','change_customer_loans','change_customer_deposits'])]
     for group,fields in groups:
      row=f[group][0]
      for field in fields:
       ev=row['field_evidence'][field];value=row[field]
       assert value is not None,(group,field,ev)
       assert value==ev['value'],(group,field,value,ev)
       displayed=page.evaluate("v=>{const n=Number(v),s=n<0?'-':'',a=Math.abs(n);const fmt=(x,d)=>x.toLocaleString('vi-VN',{minimumFractionDigits:d,maximumFractionDigits:d});return a>=1e12?s+fmt(a/1e12,2)+' nghìn tỷ đ':a>=1e9?s+fmt(a/1e9,2)+' tỷ đ':a>=1e6?s+fmt(a/1e6,2)+' triệu đ':s+fmt(a,0)+' đ';}",value)
       assert displayed in text,(group,field,displayed)
       checks.append({'group':group,'field':field,**ev,'display':displayed})
     (ROOT/'docs/verification/acb-vas-cell-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    results.append({'symbol':symbol,'pe':ratio.get('pe'),'roe':ratio.get('roe'),'period':ratio.get('period',ratio.get('year')),'score':score,'status':response.value.status,'technical_rendered_seconds':chart_seconds,'chart_stage_fhsc_requests':price_response.value.headers.get('x-fhsc-requests'),'chart_stage_financial_requests':price_response.value.headers.get('x-fhsc-financial-requests'),'analysis_to_finance_ready_seconds':finance_seconds,'performance_marks_ms':marks,'fhsc_requests':response.value.headers.get('x-fhsc-requests'),'seconds':response.value.headers.get('x-analysis-seconds')})
    page.locator('#tab-fundamental').screenshot(path=str(ROOT/f'docs/verification/finance-ui-{symbol}.png'))
   assert not errors,errors
   (ROOT/'docs/verification/auto-finance-ui-result.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
   print('PASS',json.dumps(results));browser.close()
 finally:server.shutdown();thread.join(timeout=5)
