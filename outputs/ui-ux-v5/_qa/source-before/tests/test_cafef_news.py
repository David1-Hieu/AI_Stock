"""Offline RSS contract and portfolio integration tests. No Internet or real weights."""
import os
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from email.utils import format_datetime
from unittest.mock import Mock,patch
import requests
from services.cafef_news_provider import CafeFRSSNewsProvider
from services.portfolio_news_service import PortfolioNewsService
from ai.sentiment.predictor import SentimentPredictor
from database import init_db,upsert_holding
from database import news as db

def rss(items):
    return ('<?xml version="1.0"?><rss version="2.0"><channel><title>CafeF</title>'+''.join(items)+'</channel></rss>').encode()

def item(title='FPT news',url='https://cafef.vn/fpt-1.chn',date=None,summary=False):
    date=format_datetime(datetime.now(timezone.utc)) if date is None else date
    return '<item><title>'+title+'</title><link>'+url+'</link>'+ ('<pubDate>'+date+'</pubDate>' if date else '')+('<description><![CDATA[<p>Actual summary</p>]]></description>' if summary else '')+'</item>'

class CafeFTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'news.db'),'NEWS_PROVIDER':'cafef_rss','NEWS_FETCH_LIMIT':'50'})
        self.env.start();init_db()
        self.network=patch('services.cafef_news_provider.requests.get');self.get=self.network.start()
        self.provider=CafeFRSSNewsProvider()
        self.predictor=Mock()
        self.predictor.status.return_value={'available':True,'model_version':'fixture-v1'}
        self.predictor.predict.return_value=SentimentPredictor.normalize([.999,.0005,.0005],{0:'negative',1:'neutral',2:'positive'})
        self.service=PortfolioNewsService(self.provider,self.predictor)
    def tearDown(self):
        self.network.stop();self.env.stop();self.tmp.cleanup()
    def feed(self,*items):self.get.return_value.content=rss(items)
    def test_normalization_timezone_html_and_link(self):
        self.feed(item(title='FPT &amp; market',date='Fri, 20 Nov 26 16:15:00 +0700',summary=True))
        row=self.provider.fetch_latest(['FPT'])[0]
        self.assertEqual(row['title'],'FPT & market')
        self.assertEqual(row['published_at'],'2026-11-20T09:15:00+00:00')
        self.assertEqual(row['url'],'https://cafef.vn/fpt-1.chn')
        self.assertEqual(row['external_id'],row['url']);self.assertEqual(row['source'],'CafeF')
        self.assertEqual(row['summary'],'Actual summary')
        self.assertEqual(self.get.call_args.kwargs['timeout'],(5,15))
    def test_missing_summary(self):
        self.feed(item());self.assertIsNone(self.provider.fetch_latest([])[0]['summary'])
    def test_missing_date_is_rejected_not_invented(self):
        self.feed(item(date=''));self.assertEqual(self.provider.fetch_latest([]),[])
        self.assertEqual(self.provider.status()['rss_rejected'],1)
    def test_duplicate_url(self):
        self.feed(item(),item());self.assertEqual(len(self.provider.fetch_latest([])),1)
        self.assertEqual(self.provider.status()['rss_duplicates'],1)
    def test_timeout_and_recovery(self):
        upsert_holding('FPT',1,40)
        self.get.side_effect=requests.Timeout()
        self.assertEqual(self.service.refresh()['reason'],'rss_fetch_failed')
        self.predictor.predict.assert_not_called()
        self.get.side_effect=None;self.feed(item())
        self.assertTrue(self.service.refresh()['available'])
    def test_invalid_rss(self):
        self.get.return_value.content=b'<html>Error</html>'
        self.assertEqual(self.provider.fetch_latest([]),[])
        self.assertFalse(self.provider.status()['available'])
    def test_portfolio_filter_reuse_impact_alerts_and_endpoints(self):
        upsert_holding('FPT',1,40)
        self.feed(item(),item('Unrelated market news','https://cafef.vn/other.chn'))
        from app import create_app
        client=create_app().test_client()
        with patch('routes.intelligence.PortfolioNewsService',return_value=self.service):
            first=client.post('/api/news/refresh').get_json()
            self.assertEqual(first['matched'],1);self.assertEqual(first['new_articles'],1)
            self.assertEqual(first['analyzed'],1);self.assertEqual(first['alerts_created'],1)
            self.predictor.predict.assert_called_once_with('FPT news')
            second=client.post('/api/portfolio/news/refresh').get_json()
            self.assertEqual(second['analyzed'],0);self.assertEqual(second['new_articles'],0)
            self.assertEqual(second['duplicates_skipped'],1);self.assertEqual(second['alerts_created'],0)
            result=client.get('/api/portfolio/news').get_json()
            self.assertEqual(len(result['data']),1)
            article=result['data'][0]
            self.assertEqual(article['label'],'negative');self.assertGreater(article['impact_score'],85)
            self.assertEqual(article['url'],'https://cafef.vn/fpt-1.chn')
            self.assertEqual(len(client.get('/api/portfolio/news/alerts').get_json()['data']),1)
            self.assertIsNotNone(db.get_sentiment(article['id'],'fixture-v1',db.article(article['id'])['content_hash']))
    def test_no_related_article_no_inference(self):
        upsert_holding('FPT',1,40);self.feed(item('HPG news'))
        self.assertEqual(self.service.refresh()['matched'],0)
        self.predictor.predict.assert_not_called();self.assertEqual(db.articles(['FPT']),[])
    def test_no_holdings_no_fetch(self):
        self.assertEqual(self.service.refresh()['processed'],0);self.get.assert_not_called()
    def test_scheduler_reuses_existing_scheduler(self):
        from monitoring.scheduler import add_news_job
        scheduler=Mock();add_news_job(scheduler)
        self.assertEqual(scheduler.add_job.call_args.kwargs['id'],'portfolio_news_refresh')
        self.assertEqual(scheduler.add_job.call_args.kwargs['minutes'],15)
        self.assertEqual(scheduler.add_job.call_args.kwargs['max_instances'],1)
    def test_changed_model_reanalyzes_without_duplicate_alert(self):
        upsert_holding('FPT',1,40);self.feed(item());self.service.refresh()
        self.predictor.status.return_value={'available':True,'model_version':'fixture-v2'}
        result=self.service.refresh()
        self.assertEqual(result['analyzed'],1);self.assertEqual(result['alerts_created'],0)
        self.assertEqual(len(db.alerts(['FPT'])),1)

class PortfolioRSSRegression(CafeFTests):
    def test_multiple_tickers_canonical_duplicates_and_inference_failure(self):
        upsert_holding('HPG',1,20);upsert_holding('PVD',1,16)
        self.feed(item('HPG và PVD','https://cafef.vn/shared.chn?utm_source=rss'),item('HPG và PVD','https://www.cafef.vn/shared.chn#top'))
        self.predictor.predict.side_effect=RuntimeError('model failed')
        first=self.service.refresh();self.assertTrue(first['available'])
        feed=self.service.feed();self.assertEqual(len(feed['data']),1);self.assertEqual(set(feed['data'][0]['symbols']),{'HPG','PVD'});self.assertIsNone(feed['data'][0].get('label'));self.assertIsNotNone(feed['last_success_at'])
        self.get.side_effect=requests.Timeout();self.assertFalse(self.service.refresh()['available']);self.assertEqual(len(self.service.feed()['data']),1)
    def test_add_remove_reindexes_saved_articles_without_network(self):
        from database import remove_holding
        upsert_holding('HPG',1,20);self.feed(item('PVD nhận hợp đồng mới','https://cafef.vn/pvd.chn'));self.service.refresh();self.assertEqual(self.service.feed()['data'],[])
        upsert_holding('PVD',1,16);self.get.reset_mock();self.assertEqual(len(self.service.feed()['data']),1);self.get.assert_not_called()
        remove_holding('PVD');self.assertEqual(self.service.feed()['data'],[])
    def test_ticker_boundaries(self):
        self.assertEqual(self.service.matcher.match({'title':'XHPG HPG123 XPVD PVD2'},['HPG','PVD']),[])
        self.assertEqual(self.service.matcher.match({'title':'PV Drilling và Tập đoàn Hòa Phát'},['HPG','PVD']),['HPG','PVD'])
    def test_each_configured_feed_once(self):
        with patch.dict(os.environ,{'CAFEF_RSS_URLS':self.provider.url+','+self.provider.url}):
            self.feed(item());self.provider.fetch_latest(['HPG','PVD']);self.assertEqual(self.get.call_count,1)

if __name__=='__main__':unittest.main()
