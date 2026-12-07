import json,time,requests,copy
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path.cwd();OUT=ROOT/'docs/verification/watch-analysis-ux-20261206';BASE='http://127.0.0.1:5012';pvd=json.loads((OUT/'api/pvd-state-live.json').read_text(encoding='utf-8'));watch=json.loads((OUT/'api/watch-live.json').read_text(encoding='utf-8'));proof=[]
cid=requests.post(BASE+'/api/chat/conversations',json={}).json()['id'];requests.post(BASE+'/api/chat/conversations/'+cid+'/turns',json={'message':'RSI của PVD thay đổi thế nào so với phiên trước?','view':{'symbol':'PVD','page':'analysis','analysis_context_id':pvd['chat_context_id'],'valuation_mode':'quarter'}})
for _ in range(60):
 conv=requests.get(BASE+'/api/chat/conversations/'+cid).json()
 if conv['turns'] and conv['turns'][-1]['status']!='running':break
 time.sleep(.1)
assert conv['turns'][-1]['response']['usage']['fhsc_http']==0 and conv['turns'][-1]['response']['usage']['ollama_generation']==0
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'])
 for phase in ['before','after']:
  print('Chat pair phase',phase,flush=True)
  c=b.new_context(viewport={'width':390,'height':844});c.add_init_script("localStorage.setItem('ai-stock.chat.global.v2',JSON.stringify({id:"+json.dumps(cid)+",open:false}));");p=c.new_page()
  if phase=='before':
   p.route('**/static/js/chatbot.js*',lambda r:r.fulfill(path=str(OUT/'before/static/js/chatbot.js')))
   p.route('**/static/css/usability.css*',lambda r:r.fulfill(path=str(OUT/'before/static/css/usability.css')))
  p.goto(BASE+'/analysis/PVD?job='+pvd['job']['id'],wait_until='domcontentloaded');p.locator('#analysisQuote .instrument-price').wait_for();p.locator('#chatBubble').click();p.wait_for_function("document.querySelector('#chatMessages').textContent.includes('50,74')");p.wait_for_timeout(100);p.screenshot(path=str(OUT/f'images/{phase}-chat-390.png'))
  if phase=='after':
   assert p.locator('#chatPanel').get_attribute('aria-modal')=='true';p.locator('#chatInput').focus();p.keyboard.press('Tab');assert p.evaluate('document.activeElement===document.querySelector("#chatForm button")');p.keyboard.press('Tab');assert p.evaluate('document.querySelector("#chatPanel").contains(document.activeElement)');p.keyboard.press('Escape');assert p.locator('#chatPanel').is_hidden() and p.evaluate('document.activeElement===document.querySelector("#chatBubble")');proof.append({'case':'Mobile chat traps Tab and Escape restores trigger focus','passed':True,'source':'QA copied SQLite, same PVD context and conversation for before/after'})
  c.close()
 # Browser back and sidebar restore pinned historic ID without a new analysis.
 c=b.new_context(viewport={'width':1440,'height':900});p=c.new_page();p.route('**/api/watchlist',lambda r:r.fulfill(json=watch));posts=[];p.on('request',lambda r:posts.append(r.url) if r.method=='POST' and r.url.endswith('/api/analysis-jobs') else None);p.goto(BASE+'/watchlist',wait_until='domcontentloaded');p.locator('#watchFilter').fill('PVD');p.locator('#watchSort').select_option('score');p.locator('a.ticker-link',has_text='PVD').click();p.locator('#analysisQuote .instrument-price').wait_for();p.go_back();p.locator('#watchFilter').wait_for();p.wait_for_timeout(200);assert p.locator('#watchFilter').input_value()=='PVD' and p.locator('#watchSort').input_value()=='score';p.locator('a.ticker-link',has_text='PVD').click();p.locator('#analysisQuote .instrument-price').wait_for();expected=p.url.split('job=')[-1];p.locator('.analysis-back-link').click();p.locator('#watchFilter').wait_for();p.locator('#sidebar a[href="/analysis"]').click();p.wait_for_url('**/analysis/PVD?*');p.locator('#analysisQuote .instrument-price').wait_for();assert 'job='+expected in p.url and not posts;proof.append({'case':'Browser Back restores list and sidebar restores exact PVD job','passed':True,'job':expected,'job_posts':0});c.close()
 # Missing financial response retains usable technical chart and retry affordance.
 f=copy.deepcopy(pvd);f['job'].update(state='partial',financial_state='failed',errors={'fundamental':'QA nguồn tài chính lỗi'});f['result']['fundamental']=None;f['result']['errors']={'fundamental':'QA nguồn tài chính lỗi'}
 c=b.new_context(viewport={'width':1440,'height':900});p=c.new_page();p.route('**/api/analysis-jobs/'+pvd['job']['id']+'*',lambda r:r.fulfill(json=f));p.goto(BASE+'/analysis/PVD?job='+pvd['job']['id']+'#technical',wait_until='domcontentloaded');p.locator('#tab-technical svg').wait_for();assert p.locator('#analysisQuote .instrument-price').inner_text()=='16,95';proof.append({'case':'QA finance failure retains price/candle chart','passed':True,'source':'Controlled partial job payload replay'});c.close();b.close()
(OUT/'api/extra-browser.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print(proof,flush=True)
