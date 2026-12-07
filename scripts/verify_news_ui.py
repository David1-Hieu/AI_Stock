import sys,os,tempfile,threading,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from unittest.mock import Mock,patch
from test_cafef_news import rss,item
from services.cafef_news_provider import CafeFRSSNewsProvider
from services.portfolio_news_service import PortfolioNewsService
from database import init_db,upsert_holding
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
import requests
out=ROOT/'docs/verification/cafef-rss';out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}):
 init_db();upsert_holding('HPG',1,20)
 predictor=Mock();predictor.status.return_value={'available':False,'model_version':None,'reason':'test_unavailable'}
 provider=CafeFRSSNewsProvider();service=PortfolioNewsService(provider,predictor)
 with patch('routes.intelligence.PortfolioNewsService',return_value=service),patch('services.cafef_news_provider.requests.get') as get:
  get.return_value.content=rss([item('HPG và PVD — bài thử UI','https://cafef.vn/shared.chn'),item('HPG và PVD — bài thử UI','https://cafef.vn/shared.chn?utm_source=rss')])
  server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});base=f'http://127.0.0.1:{server.server_port}'
    page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
    page.goto(base+'/portfolio#newsMonitor',wait_until='networkidle');page.locator('#refreshPortfolioNews').click();page.wait_for_function("document.querySelectorAll('#portfolioNews .news-card').length===1")
    assert 'Chưa phân loại' in page.locator('#portfolioNews').inner_text();assert get.call_count==1
    page.locator('#newsMonitor').screenshot(path=str(out/'ui-saved-unclassified.png'))
    page.request.post(base+'/api/portfolio',data=json.dumps({'symbol':'PVD','quantity':1,'avg_cost':16}),headers={'Content-Type':'application/json'})
    page.reload(wait_until='networkidle');assert page.locator('#portfolioNews .news-card').count()==1;assert set(page.request.get(base+'/api/portfolio/news').json()['data'][0]['symbols'])=={'HPG','PVD'};assert get.call_count==1
    page.locator('#newsMonitor').screenshot(path=str(out/'ui-multiple-symbols.png'))
    get.side_effect=requests.Timeout();page.locator('#refreshPortfolioNews').click();page.wait_for_function("!document.querySelector('#refreshPortfolioNews').disabled")
    assert page.locator('#portfolioNews .news-card').count()==1;assert 'Cập nhật thành công gần nhất' in page.locator('#newsStatus').inner_text();page.locator('#newsMonitor').screenshot(path=str(out/'ui-source-error.png'))
    page.request.delete(base+'/api/portfolio/PVD');page.reload(wait_until='networkidle');assert 'PVD' not in page.locator('#portfolioNews .news-card > p').first.inner_text()
    page.request.delete(base+'/api/portfolio/HPG');page.reload(wait_until='networkidle');assert page.locator('#portfolioNews .news-card').count()==0
    page.locator('#newsMonitor').screenshot(path=str(out/'ui-empty.png'));browser.close();print('PASS UI saved RSS, multi-symbol dedup, add/remove holdings without fetch, source error preserves saved articles/time, empty portfolio, unavailable model')
  finally:server.shutdown()
