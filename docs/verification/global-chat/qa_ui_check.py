import json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.environ['STOCK_ANALYZE_DB']=str(ROOT/'docs/verification/global-chat/ui-qa.sqlite')
from database import upsert_holding
from services.analysis_jobs import connection
with connection() as c:c.execute('DELETE FROM holdings')
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:5011';out=Path(__file__).parent;records=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});p.goto(BASE+'/portfolio');p.locator('#chatBubble').click();p.wait_for_timeout(600)
 def ask(q):
  n=p.locator('#chatMessages .user').count();p.locator('#chatInput').fill(q);p.locator('#chatForm button[type=submit]').click();p.wait_for_function('(n)=>document.querySelectorAll("#chatMessages .user").length>n',arg=n);key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");t=p.request.get(BASE+'/api/chat/conversations/'+key).json()['turns'][-1];records.append(t);return t['response']
 r=ask('Giá và RSI PVD mới nhất?');assert r['evidence']['indicators']['rsi']['value']==0;assert r['evidence']['indicators']['rsi']['date']=='2026-11-30';assert r['evidence']['analysis_date']=='2026-12-02'
 r=ask('Vị thế nào lỗ nhiều tiền nhất?');assert r['coverage']=={'eligible':0,'total':0}
 r=ask('So sánh PVD và ACB trong 5 phiên so với VNINDEX và VN30');assert r['coverage']=={'eligible':1,'total':2};assert r['evidence']['series'][0]['window']['relative_strength_vnindex'] is not None
 r=ask('RSI ACB bao nhiêu?');assert any(a['kind']=='analyze' for a in r['actions']);p.screenshot(path=str(out/'qa-missing-zero-dates.png'))
 upsert_holding('PVD',1,200);upsert_holding('HPG',200,103);p.reload();p.wait_for_timeout(700)
 r=ask('Trong danh mục mã nào giảm mạnh nhất phiên gần nhất?');assert 'PVD giảm mạnh nhất' in r['answer']
 r=ask('Vị thế nào lỗ nhiều tiền nhất?');assert r['answer'].startswith('HPG');p.screenshot(path=str(out/'qa-distinct-rankings.png'));out.joinpath('qa-ui-results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');print('QA UI passed: zero/different dates/empty/partial/missing/distinct ranking');b.close()
