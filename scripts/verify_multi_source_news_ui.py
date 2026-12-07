"""Browser verification against QA Flask started by run.ps1, live RSS/model.
The QA database contains five explicit test holdings; user's DB is untouched.
"""
import json,os,time
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import requests
ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT))
from database import news as db
out=ROOT/'docs/verification/multi-source-news';qa=out/'qa.sqlite';base='http://127.0.0.1:5001'
result={'base':base,'mode':'run.ps1 + real RSS + real model; explicit isolated UI scenarios below','checks':[]};errors=[];network=[]
for _ in range(100):
 data=requests.get(base+'/api/portfolio/news',timeout=30).json()
 if not data.get('collection_running') and data.get('last_success_at'):break
 time.sleep(1)
else:raise SystemExit('Live collection did not finish')
(out/'live-final-before-ui.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
assert data['total']>=5 and data['distribution']['unclassified']==0,data
follower=requests.get('http://127.0.0.1:5002/api/portfolio/news',timeout=30).json()
assert follower['scheduler']['leader_pid']==data['scheduler']['leader_pid']
assert follower['distribution']==data['distribution'],(follower['distribution'],data['distribution'])
result['leader_pid']=data['scheduler']['leader_pid'];result['distribution']=data['distribution'];result['checks'].append('two Flask workers, one scheduler leader; cached labels on other worker without loading weights')
with patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(qa)}),sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});page.on('pageerror',lambda e:errors.append(str(e)))
 def response(r):
  if '/api/portfolio/news' in r.url:
   network.append({'url':r.url,'status':r.status,'at':time.time()})
 page.on('response',response)
 try:
  page.goto(base+'/news',wait_until='networkidle');page.wait_for_function("document.querySelector('#newsTotal').textContent.includes('Kho RSS:')")
  assert page.locator('.nav-group a[aria-current="page"]').get_attribute('href')=='/news'
  assert page.locator('.news-card').count()>=5
  assert all(page.locator('#newsFilterSymbol option[value="'+s+'"]').count()==1 for s in ['HPG','PVD','ACB','MBB','FPT'])
  page.locator('#newsFilterSymbol').select_option('PVD');assert page.locator('.news-card').count()>=1
  assert all('PVD' in x for x in page.locator('.news-card>p:first-child').all_inner_texts())
  page.locator('#newsFilterSymbol').select_option('');page.locator('#newsFilterSource').select_option('Vietstock');assert page.locator('.news-card').count()>=1
  page.locator('#newsFilterSource').select_option('');page.locator('#newsFilterTime').select_option('1');page.locator('#newsFilterLabel').select_option('negative');expected=sum(x.get('label')=='negative' and time.time()-datetime.fromisoformat(x['published_at']).timestamp()<=86400 for x in data['data']);assert page.locator('.news-card').count()==expected
  page.locator('#newsFilterTime').select_option('all');page.locator('#newsFilterLabel').select_option('')
  page.screenshot(path=str(out/'news-desktop-live.png'),full_page=True)
  page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(250)
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),page.evaluate('[document.documentElement.scrollWidth,innerWidth]')
  page.screenshot(path=str(out/'news-mobile-live.png'),full_page=True);page.set_viewport_size({'width':1440,'height':900})
  result['checks'].append('news page, sidebar, five ticker options, source/time/label filters; desktop/mobile no overflow')
  assert db.collection_lock('qa-ui-scenarios'), 'scheduler busy; rerun when idle'
  try:
   before=len(db.recent_runs(100));busy=page.request.post(base+'/api/portfolio/news/refresh',data={}).json();assert busy['busy'];assert len(db.recent_runs(100))==before
   page.reload(wait_until='networkidle');assert page.locator('#refreshPortfolioNews').is_disabled()
   result['checks'].append('manual update while collection owns lease returns busy; no duplicate run')
   page.request.delete(base+'/api/portfolio/PVD');news=page.request.get(base+'/api/portfolio/news').json();assert all('PVD' not in x['symbols'] for x in news['data'])
   page.request.post(base+'/api/portfolio',data={'symbol':'PVD','quantity':1,'avg_cost':1});news=page.request.get(base+'/api/portfolio/news').json();assert any('PVD' in x['symbols'] for x in news['data'])
   result['checks'].append('delete/re-add PVD reuses saved catalog')
   state=db.feed_state('cafef_market');db.save_feed_state('cafef_market',dict(state,available=False,reason='QA_simulated_timeout'))
   page.reload(wait_until='networkidle');assert 'Một số nguồn lỗi' in page.locator('#newsStatus').inner_text();assert page.locator('.news-card').count()>=5
   page.screenshot(path=str(out/'news-one-source-error-qa.png'),full_page=True);db.save_feed_state('cafef_market',state)
   result['checks'].append('simulated persisted source timeout: partial state, saved cards remain')
   title='[QA fixture] HPG và PVD cùng được nhắc trong bản tin kiểm thử giao diện'
   summary='Dữ liệu thử riêng, không phải tin tài chính thật. Dùng để kiểm tra hai nguồn đăng cùng tiêu đề và mô tả, không được trộn vào kho của người dùng.'
   fixtures=[{'external_id':f'https://example.test/qa-{x}','url':f'https://example.test/qa-{x}','title':title,'summary':summary,'source':'QA fixture '+x,'published_at':datetime.now(timezone.utc).isoformat(),'fetched_at':datetime.now(timezone.utc).isoformat()} for x in ['a','b']]
   stats=db.store_catalog(fixtures);assert stats['cross_source_duplicates']==1
   page.reload(wait_until='networkidle');assert page.get_by_text(title,exact=True).count()==1
   assert 'Cũng được đăng bởi: QA fixture b' in page.locator('#portfolioNews').inner_text()
   page.locator('#newsFilterLabel').select_option('unclassified');assert page.get_by_text(title,exact=True).count()==1
   page.screenshot(path=str(out/'news-duplicate-unclassified-qa.png'),full_page=True)
   result['checks'].append('isolated duplicate fixture: one card, provenance retained, multi-symbol, unclassified filter')
   page.locator('#newsFilterLabel').select_option('')
   for symbol in ['HPG','PVD','ACB','MBB','FPT']:page.request.delete(base+'/api/portfolio/'+symbol)
   page.reload(wait_until='networkidle');assert page.locator('.news-card').count()==0;assert 'Chưa có tin liên quan' in page.locator('#portfolioNews').inner_text()
   result['checks'].append('empty portfolio: saved RSS catalog remains, no fake neutral')
  finally:
   for symbol in ['HPG','PVD','ACB','MBB','FPT']:page.request.post(base+'/api/portfolio',data={'symbol':symbol,'quantity':1,'avg_cost':1})
   from database import _db
   with _db() as c:
    ids=[r[0] for r in c.execute("SELECT id FROM news_articles WHERE source LIKE 'QA fixture %'")]
    for id in ids:
     c.execute('DELETE FROM news_alerts WHERE news_id=?',(id,));c.execute('DELETE FROM news_sentiments WHERE news_id=?',(id,));c.execute('DELETE FROM news_articles WHERE id=?',(id,))
    c.execute("DELETE FROM news_rss_catalog WHERE url_key LIKE 'https://example.test/qa-%'");c.execute("DELETE FROM news_url_aliases WHERE url_key LIKE 'https://example.test/qa-%'")
   db.release_collection('qa-ui-scenarios')
  page.goto(base+'/news',wait_until='networkidle');page.wait_for_function("!document.querySelector('#refreshPortfolioNews').disabled",timeout=60000)
  with page.expect_response('**/api/portfolio/news/refresh',timeout=180000) as reply:page.locator('#refreshPortfolioNews').click()
  manual=reply.value.json();assert manual['available'];result['manual_result']=manual
  result['checks'].append('manual button uses same live pipeline and leaves button usable')
  assert not errors,errors
 finally:
  result.update(js_errors=errors,network=network)
  (out/'browser-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');browser.close()
print(json.dumps({'checks':result['checks'],'leader_pid':result['leader_pid'],'manual':{k:result.get('manual_result',{}).get(k) for k in ['fetched','catalog_new','matched','analyzed','elapsed_seconds']},'js_errors':errors},ensure_ascii=False))
