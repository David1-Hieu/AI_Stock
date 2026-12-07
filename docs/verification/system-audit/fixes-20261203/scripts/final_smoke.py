import json,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:5012';proof={}
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900});errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.goto(BASE+'/');p.wait_for_selector('#recentRecommendations tbody tr');rows=p.locator('#recentRecommendations tbody tr').filter(has_text='PVD').filter(has_text='1/12/2026');assert rows.count()==1;assert 'Không có tín hiệu kích hoạt' in rows.inner_text(),rows.inner_text();proof['dashboard_no_trigger']={'row':rows.inner_text(),'api':p.request.get(BASE+'/api/dashboard/summary').json()};p.screenshot(path=str(OUT/'images/M04-dashboard-after.png'))
 p.close();last=json.loads((OUT/'api/offline-chat.json').read_text(encoding='utf-8'))[-1]['turn'];p=b.new_page(viewport={'width':1440,'height':900});p.add_init_script("localStorage.setItem('ai-stock.chat.global.v2',JSON.stringify({id:"+json.dumps(last['conversation_id'])+"}))");p.goto(BASE+'/news');p.locator('#chatBubble').click();answer=p.locator('[data-turn-id="'+last['id']+'"]');answer.wait_for();assert 'chưa sẵn sàng' in answer.inner_text();assert answer.get_by_role('button',name='Thử lại',exact=True).count()==1;proof['offline_restored_turn']={'turn_id':last['id'],'text':answer.inner_text()};p.close();p=b.new_page();posts=[];p.on('request',lambda r:posts.append(r.url) if r.method=='POST' else None)
 for route in ['/','/screener','/analysis/HPG','/watchlist','/portfolio','/news','/ai-reports','/settings']:
  r=p.goto('http://127.0.0.1:5000'+route);assert r.status==200;proof[route]=r.status
 assert not any(x.endswith('/api/analysis-jobs') for x in posts),posts;proof['page_errors']=errors;assert not errors;b.close()
(OUT/'api/final-smoke.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS dashboard no_trigger, restored chat retry, eight main routes/no new analysis')
