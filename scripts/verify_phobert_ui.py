import sys,os,json,tempfile,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
import torch
torch.set_num_threads(2)
from unittest.mock import Mock,patch
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from ai.sentiment.predictor import get_sentiment_predictor
from services.portfolio_news_service import PortfolioNewsService
from database import init_db,upsert_holding
from app import create_app
out=ROOT/'docs/verification/phobert-new'
audit=json.loads((out/'inference-audit.json').read_text(encoding='utf8'));article=audit['real_article'];assert article
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db','SENTIMENT_WORD_SEGMENTATION':'false'}):
 init_db();upsert_holding('FPT',1,1)
 provider=Mock();provider.status.return_value={'available':True,'provider':'verified_public_rss_replay'};provider.fetch_latest.return_value=[article]
 predictor=get_sentiment_predictor();assert predictor.status()['available']
 service=PortfolioNewsService(provider,predictor)
 with patch('routes.intelligence.PortfolioNewsService',return_value=service):
  server=make_server('127.0.0.1',0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/api/agent/status',lambda r:r.fulfill(json={'online':False}))
    # User's actual restarted Flask: no sentiment API interception.
    page.goto('http://127.0.0.1:5000/analysis',wait_until='networkidle');page.locator('#manualSentiment summary').click();page.locator('#sentimentText').fill(article['title']);page.locator('#sentimentSubmit').click();page.wait_for_function("document.querySelector('#sentimentStatus').textContent==='Đã phân tích xong.'",timeout=180000)
    assert page.locator('#sentimentResult strong').inner_text()=='Trung tính';page.locator('#manualSentiment').screenshot(path=str(out/'manual-live-ui.png'))
    page.locator('#sentimentText').fill('<br> _');page.locator('#sentimentSubmit').click();page.wait_for_function("document.querySelector('#sentimentStatus').textContent.includes('rỗng sau')");assert page.locator('#sentimentResult').inner_text()=='Chưa phân loại';page.locator('#manualSentiment').screenshot(path=str(out/'manual-empty-clean.png'))
    # Isolated holdings, captured real RSS title, same actual checkpoint.
    page.goto(f'http://127.0.0.1:{server.server_port}/portfolio#newsMonitor',wait_until='networkidle');page.locator('#refreshPortfolioNews').click();page.wait_for_function("document.querySelectorAll('#portfolioNews .news-card').length===1",timeout=180000)
    assert article['title'] in page.locator('#portfolioNews').inner_text();assert 'Trung tính' in page.locator('#portfolioNews').inner_text();page.locator('#newsMonitor').screenshot(path=str(out/'portfolio-real-checkpoint.png'))
    assert not errors,errors
    browser.close();print('PASS manual actual Flask5000 + empty cleaned input; portfolio isolated DB with captured real RSS and actual new checkpoint; no sentiment mocks')
  finally:server.shutdown()
