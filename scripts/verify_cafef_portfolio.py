"""Real public RSS + real existing PhoBERT; isolated SQLite holdings."""
import sys,os,json,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
from unittest.mock import patch
from services.cafef_news_provider import CafeFRSSNewsProvider
from services.portfolio_news_service import PortfolioNewsService
from database import init_db,upsert_holding
from app import create_app
out=ROOT/'docs/verification/cafef-rss';out.mkdir(exist_ok=True,parents=True)
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/news.db','CAFEF_RSS_URLS':'https://cafef.vn/thi-truong-chung-khoan.rss,https://cafef.vn/doanh-nghiep.rss'}):
 init_db();upsert_holding('HPG',1,20);upsert_holding('PVD',1,16)
 provider=CafeFRSSNewsProvider();service=PortfolioNewsService(provider=provider)
 with patch('routes.intelligence.PortfolioNewsService',return_value=service):
  client=create_app().test_client();refresh=client.post('/api/portfolio/news/refresh').get_json();feed=client.get('/api/portfolio/news').get_json()
 (out/'live-result.json').write_text(json.dumps({'mode':'real RSS and configured real PhoBERT; temporary DB, test holdings','refresh':refresh,'feed':feed},ensure_ascii=False,indent=2,default=str),encoding='utf8')
 print(json.dumps({'refresh':refresh,'titles':[(x['symbols'],x['title'],x.get('label')) for x in feed['data']]},ensure_ascii=False),flush=True)
