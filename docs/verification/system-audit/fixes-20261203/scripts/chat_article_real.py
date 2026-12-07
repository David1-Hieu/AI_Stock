import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path('D:\\Graduate project\\Graduate project');OUT=ROOT/'docs/verification/system-audit/fixes-20261203';BASE='http://127.0.0.1:5012';records=[];errors=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900},device_scale_factor=1);p.on('pageerror',lambda e:errors.append(str(e)));p.goto(BASE+'/news');p.locator('#chatBubble').click();p.wait_for_selector('#chatQuick button')
 def data():
  key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");return p.request.get(BASE+'/api/chat/conversations/'+key).json()
 def send(q):
  n=len(data()['turns']);p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click()
  for _ in range(80):
   d=data()
   if len(d['turns'])>n:return d['turns'][-1]['id']
   p.wait_for_timeout(100)
  raise AssertionError('not registered')
 def wait(tid):
  start=time.perf_counter()
  for _ in range(150):
   t=next(t for t in data()['turns'] if t['id']==tid)
   if t['status']!='running':records.append({'turn':t,'seconds_observed':round(time.perf_counter()-start,3)});return t
   p.wait_for_timeout(1000)
  raise AssertionError('model timeout')
 news=wait(send('Gần đây HPG có tin gì?'));items=news['response']['news'];index=next(i for i,x in enumerate(items) if '100 tỷ' in x['title']);li=p.locator('#chatMessages .assistant').last.locator('ol li').nth(index);li.get_by_role('button',name='Hỏi về bài này',exact=True).click();p.wait_for_function('()=>document.querySelector("#chatQuick").textContent.includes("Ba ý chính")');p.wait_for_timeout(1300);p.screenshot(path=str(OUT/'images/14-chatbot-bai-bao-goi-y.png'));summary=p.get_by_role('button',name='Ba ý chính của bài là gì?',exact=True)
 before=len(data()['turns']);summary.click()
 for _ in range(80):
  d=data()
  if len(d['turns'])>before:break
  p.wait_for_timeout(100)
 summed=wait(d['turns'][-1]['id']);assert summed['response'].get('success'),summed;assert summed['response']['article']['id']==items[index]['article_id']
 asked=send('Bạn giải thích lại rõ giúp tôi: con số 100 tỷ trong bài là riêng quý III hay lũy kế?');before=len(data()['turns'])
 # Select another actual news card while the first answer is being generated.
 cards=p.locator('#newsMonitor .news-card');cards.first.wait_for();p.locator('#chatClose').click();cards.first.get_by_role('button',name='Hỏi về bài này',exact=True).click()
 for _ in range(80):
  d=data()
  if len(d['turns'])>before:break
  p.wait_for_timeout(100)
 chosen=wait(d['turns'][-1]['id']);answered=wait(asked);assert answered['response'].get('success'),answered;assert answered['response']['article']['id']==items[index]['article_id'];assert data()['state']['article_id']==chosen['response']['article']['id'];assert answered['response']['usage']['fhsc_http']==0;assert answered['response']['usage']['ollama_generation']==1
 p.wait_for_timeout(1300);p.screenshot(path=str(OUT/'images/15-chatbot-qwen-phan-hoi-dung-luot.png'));b.close()
OUT.joinpath('api/chat-article-real.json').write_text(json.dumps({'records':records,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');print('Qwen real PASS',[(x['turn']['user_text'],x['turn']['response'].get('usage'),x['turn']['response'].get('generation_seconds')) for x in records])
