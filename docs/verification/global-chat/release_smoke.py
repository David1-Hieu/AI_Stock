import json
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:5000';out=Path(__file__).parent;records=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.goto(BASE+'/portfolio');p.locator('#chatBubble').click();p.wait_for_timeout(400)
 for q in ['EPS P/E P/B mới nhất của PVD theo quý?','Điểm kỹ thuật và tín hiệu của PVD trong 5 phiên?','EPS của PVD theo năm 2025?','Còn HPG?']:
  n=p.locator('#chatMessages .user').count();p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click();p.wait_for_function('(n)=>document.querySelectorAll("#chatMessages .user").length>n',arg=n);key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");t=p.request.get(BASE+'/api/chat/conversations/'+key).json()['turns'][-1];records.append(t);print(t['response']['answer'],flush=True);assert t['response']['usage']['fhsc_http']==t['response']['usage']['ollama_generation']==0
 state=p.request.get(BASE+'/api/chat/conversations/'+key).json()['state'];assert state['symbol']=='HPG';assert state['valuation_mode']=='year';source=p.locator('#chatMessages .assistant').last.locator('a').first.get_attribute('href');p.goto(BASE+source);assert p.locator('h1').inner_text().startswith('HPG');out.joinpath('release-smoke-results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');b.close()
