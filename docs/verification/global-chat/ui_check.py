import json,time,os
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path('docs/verification/global-chat');BASE='http://127.0.0.1:5000';records=[];network=[];errors=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:network.append({'url':r.url,'status':r.status}) if '/api/' in r.url else None)
 page.goto(BASE+'/portfolio');page.evaluate("localStorage.removeItem('ai-stock.chat.global.v2')");page.reload();page.locator('#chatBubble').click();page.wait_for_timeout(500)
 def ask(q,tag):
  before=page.locator('#chatMessages .assistant').count();page.locator('#chatInput').fill(q);page.locator('#chatForm button[type=submit]').click();page.wait_for_function('(n)=>document.querySelectorAll("#chatMessages .assistant").length>n',arg=before);page.wait_for_timeout(150)
  key=page.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");data=page.request.get(BASE+'/api/chat/conversations/'+key).json();turn=data['turns'][-1];records.append({'tag':tag,'question':q,'turn':turn});print(tag,turn['response'].get('answer','')[:300],flush=True);return turn
 a=ask('Giá và RSI mới nhất của PVD là bao nhiêu?','pvd-latest');assert a['response']['evidence']['symbol']=='PVD'
 ask('Trong 5 phiên có vượt VN30 không?','pvd-vn30');ask('Còn HPG?','hpg-follow');page.screenshot(path=str(OUT/'desktop-portfolio-chat.png'))
 source=page.locator('#chatMessages .assistant').last.locator('a').first.get_attribute('href');page.goto(BASE+source);page.wait_for_selector('#chatPanel:visible');page.wait_for_timeout(400);assert page.locator('#chatMessages .user').count()==3
 page.locator('#chatClose').click();page.locator('#chatBubble').click();assert page.locator('#chatMessages .user').count()==3
 page.goto(BASE+'/analysis/ACB');page.wait_for_function('()=>window.analysisChatContext?.analysis_context_id',timeout=20000);ask('RSI của PVD bao nhiêu?','explicit-pvd-on-acb')
 page.goto(BASE+'/analysis/PVD?job=6102659202a041488b018a4a984c1783');page.wait_for_function('()=>window.analysisChatContext?.analysis_context_id',timeout=20000);old=ask('RSI phiên này?','pvd-old');new=ask('RSI mới nhất đã lưu?','pvd-new');assert old['response']['evidence']['analysis_date']=='2026-12-01';assert new['response']['evidence']['indicators']['rsi']['date']=='2026-12-02'
 ask('EPS P/E P/B theo quý?','quarter');ask('EPS P/E P/B theo năm 2025?','annual')
 page.goto(BASE+'/portfolio');page.wait_for_timeout(500);ask('Trong danh mục mã nào giảm mạnh nhất phiên gần nhất?','daily-ranking');ask('Vị thế nào đang lỗ nhiều tiền nhất?','position-ranking')
 ask('So sánh PVD và HPG trong 5 phiên về mức tăng, RSI và hiệu suất so với VNINDEX.','comparison');page.screenshot(path=str(OUT/'desktop-comparison.png'))
 page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(300);page.screenshot(path=str(OUT/'mobile-comparison.png'));assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'whole-page horizontal overflow'
 page.goto(BASE+'/watchlist');page.wait_for_timeout(500);assert page.locator('#chatMessages .user').count()>=10;ask('Mã nào trong danh sách theo dõi có tín hiệu mới?','watch-signals');page.set_viewport_size({'width':1440,'height':900});ask('Gần đây HPG có tin gì?','hpg-news');page.screenshot(path=str(OUT/'desktop-news.png'))
 key=page.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");records.append({'conversation_id':key});(OUT/'ui-real-results.json').write_text(json.dumps({'records':records,'network':network,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');assert not errors,errors;browser.close()
