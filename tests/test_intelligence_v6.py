"""Synthetic fixtures belong only to tests; no articles are seeded in production."""
import os,sys,tempfile,unittest,json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from ai.sentiment.predictor import SentimentPredictor
from services.news_impact_service import NewsImpactService
from services.news_matcher import StockNewsMatcher
from services.portfolio_news_service import PortfolioNewsService
from data.providers.vnstock_provider import _standardize,VnstockMarketDataProvider
from database import init_db,upsert_holding
from database import news as db

class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'test.db'),'NEWS_PROVIDER':'none','SENTIMENT_MODEL_PATH':'','SENTIMENT_METADATA_PATH':''})
        self.env.start();init_db()
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def test_idempotent_migration_preserves_holdings(self):
        from database import get_holdings
        upsert_holding('FPT',10,40);init_db();init_db()
        self.assertEqual(get_holdings()[0]['quantity'],10)
    def test_market_schema_and_duplicates(self):
        frame=pd.DataFrame({'time':['2026-11-01','2026-11-01'],'open':[1,2],'high':[3,3],'low':[1,1],'close':[2,3],'volume':[10,20]})
        result=_standardize(frame,'test')
        self.assertEqual(list(result.columns),['date','open','high','low','close','volume'])
        self.assertEqual(len(result),1);self.assertEqual(result.iloc[0]['close'],3)
        with self.assertRaises(ValueError):_standardize(frame.drop(columns='volume'),'test')
    def test_market_v6_routing(self):
        from types import SimpleNamespace
        raw=pd.DataFrame({'time':['2026-11-01'],'open':[1],'high':[2],'low':[1],'close':[2],'volume':[10]})
        market=Mock();market.equity.return_value.ohlcv.return_value=raw
        factory=Mock(return_value=market)
        with patch.dict(sys.modules,{'vnstock':SimpleNamespace(Market=factory)}):
            VnstockMarketDataProvider('dnse').get_ohlcv('FPT','2026-11-01','2026-11-02')
        factory.assert_called_once_with('dnse');market.equity.assert_called_once_with('FPT')
    def test_missing_model_safe(self):
        status=SentimentPredictor().status()
        self.assertFalse(status['available']);self.assertEqual(status['reason'],'model_not_found')
    def test_corrupted_metadata_safe(self):
        model=Path(self.tmp.name)/'model.pth';model.write_bytes(b'not a checkpoint')
        metadata=Path(self.tmp.name)/'metadata.json';metadata.write_text('{bad')
        with patch.dict(os.environ,{'SENTIMENT_MODEL_PATH':str(model),'SENTIMENT_METADATA_PATH':str(metadata)}):
            status=SentimentPredictor().status()
        self.assertEqual(status['reason'],'model_or_metadata_invalid')
        self.assertNotIn(self.tmp.name,json.dumps(status))
    def test_no_architecture_guess(self):
        model=Path(self.tmp.name)/'model.pth';model.write_bytes(b'checkpoint')
        with patch.dict(os.environ,{'SENTIMENT_MODEL_PATH':str(model)}):
            self.assertEqual(SentimentPredictor().status()['reason'],'training_metadata_missing')
    def test_explicit_label_mapping(self):
        result=SentimentPredictor.normalize([.91,.03,.06],{0:'negative',1:'positive',2:'neutral'})
        self.assertEqual(result['label'],'negative');self.assertAlmostEqual(result['sentiment_score'],-.88)
    def test_matcher_boundary_aliases(self):
        m=StockNewsMatcher()
        self.assertEqual(m.match({'title':'Hòa Phát công bố báo cáo'},['HPG','FPT']),['HPG'])
        self.assertEqual(m.match({'title':'AFPTX'},['FPT']),[])
    def test_impact_decay(self):
        now=datetime.now(timezone.utc);sent={'sentiment_score':1,'confidence':1};impact=NewsImpactService()
        self.assertEqual(impact.score(sent,now.isoformat(),now)['severity'],'CRITICAL')
        self.assertEqual(impact.score(sent,(now-timedelta(hours=24)).isoformat(),now)['impact_score'],50)
    def test_provider_unavailable(self):
        result=PortfolioNewsService().refresh();self.assertFalse(result['available']);self.assertEqual(result['processed'],0)
    def test_duplicate_pipeline_and_alert(self):
        upsert_holding('HPG',10,25)
        upsert_holding('FPT',10,40)
        provider=Mock();provider.status.return_value={'available':True}
        provider.fetch_latest.return_value=[{'external_id':'test-1','title':'Hòa Phát và FPT fixture','source':'test fixture','published_at':datetime.now(timezone.utc).isoformat(),'url':'javascript:alert(1)'}]
        predictor=Mock();predictor.status.return_value={'available':True,'model_version':'test-v1'}
        predictor.predict.return_value=SentimentPredictor.normalize([.99,.005,.005],{0:'negative',1:'positive',2:'neutral'})
        service=PortfolioNewsService(provider,predictor)
        self.assertEqual(service.refresh()['processed'],2);service.refresh()
        predictor.predict.assert_called_once_with("Hòa Phát và FPT fixture")
        feed=service.feed();self.assertEqual(len(feed['data']),2);self.assertIsNone(feed['data'][0]['url'])
        self.assertEqual(feed['distribution']['negative'],2);self.assertEqual(len(feed['alerts']),2)
        self.assertTrue(db.mark_read(feed['alerts'][0]['id']))
        self.assertEqual(service.feed()['alerts'][0]['is_read'],1)
        self.assertEqual(service.context(news_id=feed['data'][0]['id'])['selected_article']['symbol'],feed['data'][0]['symbol'])
    def test_empty_news(self):
        upsert_holding('FPT',1,40);provider=Mock();provider.status.return_value={'available':True};provider.fetch_latest.return_value=[]
        service=PortfolioNewsService(provider=provider)
        self.assertEqual(service.refresh()['processed'],0);self.assertEqual(service.feed()['data'],[])
    def test_endpoints_and_pnl(self):
        from app import create_app
        from database import upsert_analysis_snapshot_v2
        c=create_app().test_client()
        self.assertEqual(c.get('/api/ai/sentiment/status').status_code,200)
        self.assertFalse(c.get('/api/portfolio/news').get_json()['available'])
        self.assertEqual(c.post('/api/news/alerts/999/read').status_code,404)
        self.assertEqual(c.post('/api/chat',json={'message':'test','news_id':'bad'}).status_code,400)
        c.post('/api/portfolio',json={'symbol':'FPT','quantity':10,'avg_cost':40})
        upsert_analysis_snapshot_v2({'symbol':'FPT','trade_date':'2026-11-20','close':45,'is_benchmark':0,'captured_at':'2026-11-20T10:00:00+07:00'})
        with patch('services.price_history_refresh.refresh_universe',return_value={}):
            data=c.get('/api/portfolio').get_json()['data'][0]
        self.assertEqual(data['market_value'],450);self.assertEqual(data['pl_percent'],12.5)
        c.delete('/api/portfolio/FPT');self.assertEqual(c.get('/api/portfolio').get_json()['data'],[])
if __name__=='__main__':unittest.main()
