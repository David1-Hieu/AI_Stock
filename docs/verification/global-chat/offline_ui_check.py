import json
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:5000';out=Path('docs/verification/global-chat');records=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':390,'height':844});p.goto(BASE+'/portfolio');p.evaluate("localStorage.removeItem('ai-stock.chat.global.v2')");p.reload();p.locator('#chatBubble').click();p.wait_for_timeout(500)
 for q in ['Giá và RSI PVD mới nhất?','Trong 5 phiên có vượt VN30 không?','Còn HPG?','Vị thế nào lỗ nhiều tiền nhất?','So sánh PVD và HPG trong 5 phiên về RSI và mức tăng so với VNINDEX','Gần đây HPG có tin gì?']:
  n=p.locator('#chatMessages .user').count();p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click();p.wait_for_function('(n)=>document.querySelectorAll("#chatMessages .user").length>n',arg=n);key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");t=p.request.get(BASE+'/api/chat/conversations/'+key).json()['turns'][-1];assert t['status']=='complete';assert all(v==0 for v in t['response']['usage'].values());records.append(t)
 # A summary saved earlier remains usable with Ollama physically stopped.
 key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");r=p.request.post(BASE+'/api/chat/conversations/'+key+'/turns',data={'message':'Tóm tắt bài thứ hai','request_key':'cached-offline'}).json();tid=r['turn_id']
 for _ in range(100):
  t=p.request.get(BASE+'/api/chat/conversations/'+key).json()['turns'][-1]
  if t['status']!='running':break
  p.wait_for_timeout(100)
 assert t['response'].get('cache_hit') is True,t;assert t['response']['usage']['ollama_generation']==0;records.append(t)
 p.wait_for_timeout(1200);p.screenshot(path=str(out/'mobile-ollama-off.png'));(out/'offline-real-results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');print('offline direct turns',len(records)-1,'cached summary',t['response']['cache_hit']);b.close()
