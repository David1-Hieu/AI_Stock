import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path('docs/verification/global-chat');BASE='http://127.0.0.1:5000';record=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.goto(BASE+'/portfolio');p.evaluate("localStorage.removeItem('ai-stock.chat.global.v2')");p.reload();p.locator('#chatBubble').click();p.wait_for_timeout(600)
 def data():
  key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");return p.request.get(BASE+'/api/chat/conversations/'+key).json()
 def send(q):
  n=len(data()['turns']);p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click()
  for _ in range(100):
   d=data()
   if len(d['turns'])>n:return d['turns'][-1]['id']
   p.wait_for_timeout(100)
  raise AssertionError('no turn registered')
 def wait(tid):
  started=time.monotonic()
  for _ in range(180):
   d=data();t=next(t for t in d['turns'] if t['id']==tid)
   if t['status']!='running':record.append({'turn':t,'observed_seconds':round(time.monotonic()-started,3)});print(t['status'],str(t['response'])[:1700],flush=True);return t
   p.wait_for_timeout(1000)
  raise AssertionError('turn timeout')
 wait(send('Gần đây HPG có tin gì?'));summary=send('Tóm tắt bài thứ hai');p.goto(BASE+'/watchlist');p.wait_for_timeout(800);t=wait(summary);assert t['response']['article']['id']==11
 period=send('Con số 100 tỷ trong bài là riêng quý III hay lũy kế?')
 key=data()['id'];response=p.request.post(BASE+'/api/chat/conversations/'+key+'/turns',data={'message':'Hỏi về bài đã chọn','action':{'kind':'article','article_id':1,'action':'ask'},'request_key':'article-switch'}).json();other=response['turn_id'];wait(other);t=wait(period);assert t['response']['article']['id']==11
 p.wait_for_timeout(1600);p.screenshot(path=str(OUT/'desktop-article-chat.png'));saved=data();(OUT/'article-real-results.json').write_text(json.dumps({'records':record,'conversation':saved},ensure_ascii=False,indent=2),encoding='utf-8');b.close()
