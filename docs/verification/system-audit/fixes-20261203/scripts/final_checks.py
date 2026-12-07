import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path('D:\\Graduate project\\Graduate project');OUT=ROOT/'docs/verification/system-audit/fixes-20261203';BASE='http://127.0.0.1:5012';proof={};errs=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900});p.on('pageerror',lambda e:errs.append(str(e)))
 dashboard=json.loads((OUT/'fixtures/dashboard.json').read_text(encoding='utf-8'));dashboard['benchmarks']['VN30']=None
 p.route('**/api/dashboard/summary',lambda r:r.fulfill(content_type='application/json',body=json.dumps(dashboard)));p.goto(BASE+'/');p.wait_for_function('()=>document.querySelector("#vnindexValue").textContent!=="—"');assert p.locator('#vn30Value').inner_text() in ('—','N/A');assert 'NaN' not in p.locator('main').inner_text();proof['overview_missing_index']={'VNINDEX':p.locator('#vnindexValue').inner_text(),'VN30':p.locator('#vn30Value').inner_text()};p.screenshot(path=str(OUT/'images/16-tong-quan-thieu-vn30.png'))
 held=[];p.route('**/api/analysis-jobs/audit-pvd-20261120',lambda r:held.append(r));p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.locator('#chatBubble').click();p.wait_for_selector('#chatQuick button')
 def ask(q):
  p.locator('#chatInput').fill(q)
  with p.expect_response(lambda r:'/turns' in r.url and r.request.method=='POST') as res:p.locator('#chatForm button[type=submit]').click()
  return res.value.json()
 r=ask('RSI phiên này là bao nhiêu?');assert r['response'].get('data_pending'),r;assert all(v==0 for v in r['response']['usage'].values());proof['pending_context']=r
 for route in held:route.continue_()
 p.unroute('**/api/analysis-jobs/audit-pvd-20261120');p.wait_for_function('()=>window.analysisChatContext?.analysis_context_id');p.locator('[data-tab="fundamental"]').click();p.wait_for_selector('#valuationGroup');p.locator('input[name="valuationMode"][value="quarter"]').check()
 r=ask('P/E, P/B và EPS của PVD ở bản đang xem?');proof['valuation_quarter']=r;assert '16,61' in r['response']['answer'] and '975' in r['response']['answer'];assert all(v==0 for v in r['response']['usage'].values())
 p.locator('input[name="valuationMode"][value="year"]').check();r=ask('P/E, P/B và EPS của PVD ở bản đang xem?');proof['valuation_year']=r;assert '15,17' in r['response']['answer'] and '1.868' in r['response']['answer'];assert all(v==0 for v in r['response']['usage'].values())
 p.locator('input[name="valuationMode"][value="quarter"]').check();p.wait_for_timeout(400);key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");old=p.request.get(BASE+'/api/chat/conversations/'+key).json();n=len(old['turns']);requests=[];p.on('request',lambda r:requests.append(r.url) if '/turns' in r.url and r.method=='POST' else None);p.locator('#chatQuick button').first.evaluate('e=>{e.click();e.click()}');p.wait_for_timeout(1200);new=p.request.get(BASE+'/api/chat/conversations/'+key).json();assert len(new['turns'])==n+1 and len(requests)==1,(len(new['turns'])-n,requests);proof['double_click']={'new_turns':len(new['turns'])-n,'post_requests':len(requests),'turn':new['turns'][-1]}
 proof['js_errors']=errs;assert not errs;b.close()
OUT.joinpath('api/final-ui-checks.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS overview missing index; pending context; valuation quarter/year chat; double click')
