import sys,json,time,copy,requests
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path.cwd();OUT=ROOT/'docs/verification/watch-analysis-ux-20261206';BASE='http://127.0.0.1:5012';watch=json.loads((OUT/'api/watch-live.json').read_text(encoding='utf-8'));pvd=json.loads((OUT/'api/pvd-state-live.json').read_text(encoding='utf-8'));report=[]
for _ in range(60):
 try:requests.get(BASE+'/api/diagnostics/runtime',timeout=1).raise_for_status();break
 except Exception:time.sleep(.3)
def add(name,**data):report.append({'case':name,'passed':True,**data});(OUT/'api/acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(name,flush=True)
def bind(page,payload=watch):page.route('**/api/watchlist',lambda route:route.fulfill(json=payload) if route.request.method=='GET' else route.continue_())
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 # Real Flask worker/lifecycle with QA service payload; no FHSC calls.
 ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();bind(page);h=json.loads((OUT/'api/hpg-state-live.json').read_text(encoding='utf-8'));page.goto(BASE+'/analysis/HPG?job='+h['job']['id']);page.locator('#analysisQuote .instrument-price').wait_for()
 with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')) as accepted:page.locator('#refreshAnalysis').click()
 first=accepted.value.json();jid=first['job']['id'];page.wait_for_function("document.querySelector('#analysisQuote .instrument-price')&&document.querySelector('#analysisStatus').textContent.includes('tài chính')")
 with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/api/analysis-jobs')) as duplicate:page.locator('#analysisSymbolForm button').click()
 assert duplicate.value.json()['job']['id']==jid
 page.locator('.analysis-back-link').click();page.wait_for_selector('#watchBody a.ticker-link');during=requests.get(BASE+'/api/analysis-jobs/'+jid).json();assert during['job']['state']=='running' and during['technical_result']
 requests.post(BASE+'/qa/release-finance',timeout=5)
 for _ in range(100):
  complete=requests.get(BASE+'/api/analysis-jobs/'+jid,timeout=5).json()
  if complete['job']['state']=='complete':break
  time.sleep(.1)
 assert complete['job']['state']=='complete';page.locator('a.ticker-link',has_text='HPG').click();page.locator('#scoreStrip').wait_for(state='visible');page.wait_for_function("document.querySelector('#analysisStatus').textContent.includes('khôi phục')")
 assert 'job='+jid in page.url;calls=json.loads((OUT/'api/qa-worker-calls.json').read_text(encoding='utf-8'));assert [x['step'] for x in calls]==['technical','financial-start','financial-finish'];add('QA worker continues after leaving; duplicate registration reuses job; reopen complete',job_id=jid,calls=calls,source='QA copied SQLite, real worker/routes, historical HPG payload services simulated')
 page.reload();page.locator('#analysisQuote .instrument-price').wait_for();assert 'job='+jid in page.url;add('QA F5 retains exact job',job_id=jid);ctx.close()
 for width,height in [(1440,900),(390,844)]:
  ctx=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=1);page=ctx.new_page();errs=[];page.on('pageerror',lambda e:errs.append(str(e)));synthetic=copy.deepcopy(watch)
  for i in range(26):
   row=copy.deepcopy(watch['data'][0]);row['symbol']='P'+chr(65+i//26)+chr(65+i%26);row['latest_snapshot']['close']=100+i;synthetic['data'].append(row)
  bind(page,synthetic);posts=[];page.on('request',lambda r:posts.append(r.url) if r.method=='POST' and r.url.endswith('/api/analysis-jobs') else None)
  page.goto(BASE+'/watchlist');page.locator('#watchBody a.ticker-link').first.wait_for();page.locator('#watchFilter').fill('P');page.locator('#watchSort').select_option('price');page.locator('a.ticker-link',has_text='PVD').scroll_into_view_if_needed();page.locator('.table-wrap').evaluate('(e)=>e.scrollLeft=350' if width==390 else '(e)=>e.scrollLeft=0');page.wait_for_timeout(150);position=page.evaluate('({y:scrollY,x:document.querySelector(".table-wrap").scrollLeft})');page.locator('a.ticker-link',has_text='PVD').click();page.locator('#analysisQuote .instrument-price').wait_for();saved_id=page.url.split('job=')[-1].split('&')[0]
  page.locator('[data-tab="monitor"]').click();page.reload();page.locator('#tab-monitor').wait_for(state='visible');assert page.locator('[data-tab="monitor"]').get_attribute('aria-selected')=='true'
  page.locator('.analysis-back-link').click();page.wait_for_selector('#watchBody a.ticker-link');page.wait_for_timeout(350);assert page.locator('#watchFilter').input_value()=='P' and page.locator('#watchSort').input_value()=='price';after=page.evaluate('({y:scrollY,x:document.querySelector(".table-wrap").scrollLeft})');assert abs(after['y']-position['y'])<=3 and abs(after['x']-position['x'])<=3,(position,after);assert not posts,posts
  add('Restore filter/sort/XY and analysis tab after reload '+str(width),before=position,after=after,job=saved_id,job_posts=len(posts),source='QA 26 extra rows; real saved PVD job')
  page.locator('#watchClearFilter').scroll_into_view_if_needed();page.locator('#watchClearFilter').click();page.locator('tr[data-symbol="FRT"] .stale-label').wait_for();assert '20/11/2026' in page.locator('tr[data-symbol="FRT"]').inner_text();page.locator('[data-details="FRT"]').click();assert page.locator('#watch-detail-FRT').is_visible();add('Stale signal and expandable details '+str(width))
  wrap=page.locator('.table-wrap');geom=wrap.evaluate('(e)=>({ch:e.clientHeight,sh:e.scrollHeight,cw:e.clientWidth,sw:e.scrollWidth})');assert geom['sh']==geom['ch'];page.evaluate('scrollTo(0,0)');wrap.hover();page.mouse.wheel(0,300);page.wait_for_timeout(200);assert page.evaluate('scrollY')>0
  if width==390:
   wrap.evaluate('(e)=>e.scrollLeft=e.scrollWidth');assert page.locator('tr[data-symbol="FRT"] .ticker-link').evaluate('(e)=>e.getBoundingClientRect().left')>=0;assert page.locator('tr[data-symbol="HPG"] .watch-more').evaluate('(e)=>e.getBoundingClientRect().right')<390
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');add('Natural vertical wheel/internal horizontal/sticky symbol '+str(width),geometry=geom)
  # Saved analysis and real deterministic chat, including one data-backed prompt.
  page.goto(BASE+'/analysis/PVD?job='+pvd['job']['id']);page.locator('#analysisQuote .instrument-price').wait_for();page.wait_for_function('window.analysisChatContext?.analysis_context_id');page.locator('#chatBubble').click();page.locator('#chatQuick button').first.wait_for();suggestions=page.locator('#chatQuick button').all_text_contents();assert 1<=len(suggestions)<=3 and any('PVD' in q for q in suggestions)
  selected=page.locator('#chatQuick button').filter(has_text='RSI').first;selected.click();page.wait_for_function("document.querySelector('#chatMessages').textContent.includes('50,74')",timeout=15000);page.screenshot(path=str(OUT/f'images/qa-chat-{width}.png'))
  boxes={x:page.locator(x).bounding_box() for x in ['#chatInput','#chatForm button','#chatClose']};assert all(b and b['y']>=0 and b['y']+b['height']<=height+1 for b in boxes.values()),boxes
  conversations=page.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");conversation=requests.get(BASE+'/api/chat/conversations/'+conversations).json();response=conversation['turns'][-1]['response'];assert response['usage']['fhsc_http']==0 and response['usage']['ollama_generation']==0
  add('Chat suggestion/answer/input reachable '+str(width),suggestions=suggestions,response=response,input_boxes=boxes,source='QA DB copied actual PVD saved context; backend local answer, no market/model request')
  if width==390:
   page.set_viewport_size({'width':390,'height':400});page.wait_for_timeout(100);assert page.locator('#chatForm button').bounding_box()['y']<400;assert page.locator('#chatPanel').evaluate('(e)=>e.classList.contains("chat-compact")');page.screenshot(path=str(OUT/'images/qa-chat-compact-390.png'));add('Compact visual viewport 390x400 form visible; real mobile keyboard not simulated')
  page.locator('#chatClose').click();assert page.locator('#chatPanel').is_hidden() and page.evaluate('!document.body.classList.contains("chat-open")');assert not errs,errs;add('Chat closes and no JS errors '+str(width));ctx.close()
 # Exact renderer edge states, no recomputation or fabricated production history.
 for name,mutate,expected in [('zero',lambda m:m.update(technical_score_change=0,technical_score_start=50,technical_score_end=50,signal_status='no_trigger',system_action=None),'0,0 điểm'),('missing',lambda m:m.update(technical_score_change=None,technical_score_start=None,signal_status='not_run',system_action=None),'Chưa đủ điểm'),('failed',lambda m:m.update(signal_status='failed',system_action=None),'Sinh tín hiệu gặp lỗi')]:
  fixture=copy.deepcopy(pvd);mutate(fixture['result']['monitor']);ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();page.route('**/api/analysis-jobs/'+pvd['job']['id']+'*',lambda r:r.fulfill(json=fixture));page.goto(BASE+'/analysis/PVD?job='+pvd['job']['id']+'#monitor');page.locator('#tab-monitor').wait_for(state='visible');page.wait_for_function('(s)=>document.querySelector("#tab-monitor").textContent.includes(s)',arg=expected);text=page.locator('#tab-monitor').inner_text()
  if name=='zero':assert 'Không có tín hiệu kích hoạt' in text
  if name=='missing':assert 'Thiếu điểm đầu kỳ 23/11/2026' in text and 'Chưa chạy bộ quy tắc' in text
  add('QA monitor '+name,expected=expected,source='Controlled monitor payload replay only');ctx.close()
 browser.close()
print('All acceptance cases',len(report),flush=True)
