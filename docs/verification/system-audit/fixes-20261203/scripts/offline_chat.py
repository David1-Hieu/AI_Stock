import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path('D:\\Graduate project\\Graduate project');OUT=ROOT/'docs/verification/system-audit/fixes-20261203';BASE='http://127.0.0.1:5012';records=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900});p.route('**/api/dashboard/summary',lambda r:r.fulfill(content_type='application/json',body=(OUT/'fixtures/dashboard.json').read_text(encoding='utf-8')));p.goto(BASE+'/');p.locator('#chatBubble').click();p.wait_for_selector('#chatQuick button');p.wait_for_function('()=>document.querySelector("[data-chat-ai-status]").textContent.includes("chưa sẵn sàng")');p.screenshot(path=str(OUT/'images/17-chatbot-ai-tam-dung.png'))
 def data():
  key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");return key,p.request.get(BASE+'/api/chat/conversations/'+key).json()
 def ask(q,action=None):
  key,d=data();before=len(d['turns']);started=time.perf_counter()
  if action:p.request.post(BASE+'/api/chat/conversations/'+key+'/turns',data={'message':q,'action':action})
  else:p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click()
  for _ in range(150):
   _,d=data()
   if len(d['turns'])>before and d['turns'][-1]['status']!='running':
    t=d['turns'][-1];records.append({'route':p.url,'question':q,'seconds':round(time.perf_counter()-started,3),'turn':t});OUT.joinpath('api/offline-chat-progress.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');return t
   p.wait_for_timeout(100)
  raise AssertionError('turn timeout')
 for q in ['Giá và RSI mới nhất của PVD?','Trong 5 phiên có vượt VN30 không?','Còn HPG?']:
  r=ask(q);assert r['response']['success'];assert all(v==0 for v in r['response']['usage'].values())
 p.goto(BASE+'/portfolio');p.wait_for_timeout(350);r=ask('Vị thế nào đang lỗ nhiều nhất theo số tiền?');assert all(v==0 for v in r['response']['usage'].values())
 p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.wait_for_function('()=>window.analysisChatContext?.analysis_context_id&&window.analysisChatContext?.symbol==="PVD"');r=ask('RSI phiên này là bao nhiêu?');assert r['response']['evidence']['analysis_date']=='2026-11-20';assert all(v==0 for v in r['response']['usage'].values());r=ask('RSI mới nhất đã lưu?');assert r['response']['evidence']['indicators']['rsi']['date']=='2026-12-02';assert all(v==0 for v in r['response']['usage'].values())
 p.goto(BASE+'/news');p.wait_for_timeout(300);r=ask('Gần đây có tin gì về các mã tôi đang nắm giữ?');assert r['response'].get('news');assert all(v==0 for v in r['response']['usage'].values())
 r=ask('Ba ý chính của bài là gì?',{'kind':'article','article_id':11,'action':'summary'});assert r['response']['cache_hit'] is True;assert all(v==0 for v in r['response']['usage'].values())
 r=ask('Con số 100 tỷ là riêng quý hay lũy kế?',{'kind':'article','article_id':11,'action':'ask','question':'Con số 100 tỷ là riêng quý hay lũy kế?'});assert not r['response']['success'];assert r['response'].get('retryable');assert r['response']['usage']['fhsc_http']==0;p.wait_for_timeout(1300);p.screenshot(path=str(OUT/'images/17b-chatbot-ai-loi-nhung-giu-noi-dung.png'));b.close()
OUT.joinpath('api/offline-chat.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');print('Offline PASS',len(records),'turns',[(r['question'],r['turn']['response']['usage']) for r in records])
