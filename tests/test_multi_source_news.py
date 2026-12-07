import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import Mock, patch
import requests
from database import init_db, upsert_holding, remove_holding
from database import news as db
from services.rss_news_provider import MultiSourceRSSProvider, normalize_entry
from services.portfolio_news_service import PortfolioNewsService
from ai.sentiment.predictor import SentimentPredictor


class MultiSourceNewsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.config=Path(self.tmp.name)/'sources.json'
        self.config.write_text(json.dumps({'sources':[{'id':'test','label':'Test feed','enabled':True,'feeds':[{'id':'first','url':'https://example.com/rss','enabled':True,'verified':True},{'id':'same','url':'https://example.com/rss','enabled':True,'verified':True},{'id':'unverified','url':'https://example.com/not-verified','enabled':True,'verified':False}]}]}))
        self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':self.tmp.name+'/db','NEWS_SOURCES_CONFIG':str(self.config),'NEWS_ENABLED_SOURCES':'','NEWS_RSS_RETRIES':'1','NEWS_PROVIDER':'multi_source_rss'})
        self.env.start();init_db()

    def tearDown(self):
        self.env.stop();self.tmp.cleanup()

    def response(self,status=200,headers=None):
        r=Mock();r.status_code=status;r.headers=headers or {};r.content=('<rss version="2.0"><channel><title>Test</title><item><title>HPG và PVD công bố kết quả kinh doanh</title><link>https://example.com/a</link><pubDate>'+format_datetime(datetime.now(timezone.utc))+'</pubDate></item></channel></rss>').encode()
        if status>=400:r.raise_for_status.side_effect=requests.HTTPError('failure')
        return r

    def article(self,title='HPG và PVD công bố báo cáo quý',url='https://example.com/a',source='First'):
        return {'external_id':url,'title':title,'summary':'Chi tiết kết quả kinh doanh được công bố theo báo cáo tài chính hợp nhất quý mới nhất của doanh nghiệp.', 'source':source,'url':url,'published_at':datetime.now(timezone.utc).isoformat(),'fetched_at':datetime.now(timezone.utc).isoformat()}

    def test_verified_urls_once_and_timezone(self):
        provider=MultiSourceRSSProvider()
        with patch('services.rss_news_provider.requests.get',return_value=self.response()) as get:
            rows=provider.fetch_latest(['HPG','PVD'])
        self.assertEqual(get.call_count,1)
        self.assertTrue(rows[0]['published_at'].endswith('+07:00'))
        self.assertEqual(rows[0]['original_url'],'https://example.com/a')
        self.assertEqual(provider.status()['http_requests'],1)

    def test_etag_last_modified_survive_new_provider_and_304(self):
        with patch('services.rss_news_provider.requests.get',return_value=self.response(headers={'ETag':'v1','Last-Modified':'date'})):
            rows=MultiSourceRSSProvider().fetch_latest([]);db.store_catalog(rows)
        with patch('services.rss_news_provider.requests.get',return_value=self.response(304)) as get:
            self.assertEqual(MultiSourceRSSProvider().fetch_latest([]),[])
        self.assertEqual(get.call_args.kwargs['headers']['If-None-Match'],'v1')
        self.assertEqual(get.call_args.kwargs['headers']['If-Modified-Since'],'date')
        self.assertEqual(db.catalog_count(),1)
        self.assertTrue(db.feed_state('first')['not_modified'])

    def test_feed_url_change_does_not_reuse_old_etag(self):
        with patch('services.rss_news_provider.requests.get',return_value=self.response(headers={'ETag':'old-url'})):
            MultiSourceRSSProvider().fetch_latest([])
        config=json.loads(self.config.read_text());config['sources'][0]['feeds']=config['sources'][0]['feeds'][:1];config['sources'][0]['feeds'][0]['url']='https://example.org/new-feed';self.config.write_text(json.dumps(config))
        with patch('services.rss_news_provider.requests.get',return_value=self.response()) as get:
            MultiSourceRSSProvider().fetch_latest([])
        self.assertNotIn('If-None-Match',get.call_args.kwargs['headers'])

    def test_retry_limit_and_no_retry_for_403(self):
        for status,attempts in [(503,2),(403,1)]:
            with patch('services.rss_news_provider.requests.get',return_value=self.response(status)) as get,patch('services.rss_news_provider.time.sleep'):
                p=MultiSourceRSSProvider();self.assertEqual(p.fetch_latest([]),[])
                self.assertEqual(get.call_count,attempts);self.assertFalse(p.status()['available'])

    def test_retry_after_http_date_does_not_retry_before_allowed_time(self):
        from datetime import timedelta
        value=format_datetime(datetime.now(timezone.utc)+timedelta(minutes=5))
        with patch('services.rss_news_provider.requests.get',return_value=self.response(429,{'Retry-After':value})) as get,patch('services.rss_news_provider.time.sleep') as sleep:
            provider=MultiSourceRSSProvider();self.assertEqual(provider.fetch_latest([]),[])
            self.assertEqual(get.call_count,1);sleep.assert_not_called()
            provider.fetch_latest([]);self.assertEqual(get.call_count,1)
        self.assertGreater(db.feed_state('first')['retry_not_before'],time.time())

    def test_reloader_parent_skips_scheduler_child_deduplicates_start(self):
        from services import news_scheduler as module
        fake=Mock()
        with patch.dict(os.environ,{'NEWS_SCHEDULER_ENABLED':'true','FLASK_DEBUG':'1','WERKZEUG_RUN_MAIN':''}),patch.object(module,'_MANAGERS',{}),patch.object(module.NewsScheduler,'start',return_value=fake) as start,patch.object(module.signal,'signal'),patch.object(module.start_news_scheduler,'_signal_registered',False,create=True):
            self.assertIsNone(module.start_news_scheduler());start.assert_not_called()
            with patch.dict(os.environ,{'WERKZEUG_RUN_MAIN':'true'}):
                self.assertIs(module.start_news_scheduler(),fake)
                self.assertIs(module.start_news_scheduler(),fake)
                start.assert_called_once()

    def test_partial_source_keeps_success_and_persists_state(self):
        data=json.loads(self.config.read_text());data['sources'][0]['feeds'].append({'id':'second','url':'https://example.org/rss','enabled':True,'verified':True});self.config.write_text(json.dumps(data))
        with patch('services.rss_news_provider.requests.get',side_effect=[self.response(),self.response(403)]):
            p=MultiSourceRSSProvider();self.assertEqual(len(p.fetch_latest([])),1);self.assertTrue(p.status()['partial'])
        self.assertEqual(db.feed_state('second')['http_status'],403)
        init_db();self.assertIsNotNone(db.feed_state('first')['last_success_at'])

    def test_conservative_cross_source_dedup_and_provenance(self):
        a=self.article();b=self.article(url='https://other.example/b',source='Second')
        result=db.store_catalog([a,b]);self.assertEqual(result['cross_source_duplicates'],1);self.assertEqual(db.catalog_count(),1)
        self.assertEqual(db.catalog()[0]['provenance'][0]['source'],'Second')
        c=self.article(title='HPG và PVD có kế hoạch mới khác',url='https://example.com/c')
        self.assertEqual(db.store_catalog([c])['catalog_new'],1)
        d=self.article(url='https://other.example/d',source='Third');d['summary']='Một nội dung hoàn toàn khác.'
        self.assertEqual(db.store_catalog([d])['title_candidates'],1);self.assertEqual(db.catalog_count(),3)

    def test_financial_signs_are_not_erased_during_duplicate_matching(self):
        a=self.article(title='HPG: Biến động lợi nhuận -30% trong kỳ báo cáo')
        b=self.article(title='HPG: Biến động lợi nhuận +30% trong kỳ báo cáo',url='https://other.example/b',source='Second')
        stats=db.store_catalog([a,b])
        self.assertEqual(stats['cross_source_duplicates'],0)
        self.assertEqual(db.catalog_count(),2)

    def test_sqlite_collection_lock_between_connections_and_recovery(self):
        self.assertTrue(db.collection_lock('first'))
        self.assertFalse(db.collection_lock('second'))
        db.release_collection('not-owner');self.assertTrue(db.collection_running())
        db.release_collection('first');self.assertTrue(db.collection_lock('second'))
        db.release_collection('second')
        self.assertTrue(db.collection_lock('expired',ttl=-1));self.assertTrue(db.collection_lock('new'))
        db.release_collection('new')

    def test_original_title_multisymbol_saved_catalog_and_model_failure(self):
        upsert_holding('HPG',1,1);upsert_holding('PVD',1,1)
        provider=Mock();provider.status.return_value={'available':True,'provider':'test'};provider.fetch_latest.return_value=[self.article()]
        predictor=Mock();predictor.status.return_value={'available':True,'model_version':'v1'};predictor.predict.side_effect=RuntimeError('model missing')
        service=PortfolioNewsService(provider,predictor)
        result=service.refresh();self.assertTrue(result['available']);self.assertEqual(result['matched'],1)
        items=service.feed()['data'];self.assertEqual(len(items),1);self.assertEqual(set(items[0]['related_symbols']),{'HPG','PVD'})
        self.assertIsNone(items[0].get('label'))
        self.assertTrue(items[0]['published_at'].endswith('+07:00'))
        self.assertTrue(db.article(items[0]['id'])['published_at'].endswith('+07:00'))
        remove_holding('PVD');self.assertEqual(service.feed()['data'][0]['symbols'],['HPG'])
        self.assertIsNotNone(db.recent_runs()[0]['finished_at'])

    def test_manual_while_another_process_owns_collection_is_busy(self):
        db.collection_lock('scheduler')
        service=PortfolioNewsService(provider=MultiSourceRSSProvider())
        with patch('services.rss_news_provider.requests.get') as get:
            self.assertTrue(service.refresh()['busy']);get.assert_not_called()
        db.release_collection('scheduler')

    def test_empty_portfolio_collects_catalog_without_model(self):
        predictor=Mock();predictor.status.return_value={'available':False}
        with patch('services.rss_news_provider.requests.get',return_value=self.response()):
            r=PortfolioNewsService(MultiSourceRSSProvider(),predictor).refresh()
        self.assertTrue(r['available']);self.assertEqual(db.catalog_count(),1);predictor.predict.assert_not_called()

    def test_five_company_aliases_and_boundaries(self):
        from services.news_matcher import StockNewsMatcher
        m=StockNewsMatcher()
        self.assertEqual(m.match({'title':'Hòa Phát, PV Drilling, Ngân hàng Á Châu, Ngân hàng Quân đội và FPT Software'},['HPG','PVD','ACB','MBB','FPT']),['HPG','PVD','ACB','MBB','FPT'])
        self.assertEqual(m.match({'title':'XHPG HPG123 XPVD PVD2 MB tăng bộ nhớ'},['HPG','PVD','MBB']),[])
        self.assertEqual(m.match({'title':'Chủ tịch FPT Retail nói về Long Châu'},['FPT']),[])
        self.assertEqual(m.match({'title':'Tập đoàn FPT trao đổi với FPT Retail'},['FPT']),['FPT'])

    def test_saved_model_version_reads_after_restart_without_loading_weights(self):
        upsert_holding('HPG',1,1)
        item=self.article(title='HPG báo cáo kết quả')
        db.store_catalog([item])
        predictor=Mock();predictor.status.return_value={'available':False,'model_version':None,'cache_signature':'same-files'}
        db.save_feed_state('__sentiment_model__',{'available':True,'model_version':'trained-version','cache_signature':'same-files'})
        service=PortfolioNewsService(MultiSourceRSSProvider(),predictor)
        row=service.feed()['data'][0]
        import hashlib
        digest=hashlib.sha256(item['title'].encode()).hexdigest()
        value=SentimentPredictor.normalize([.1,.2,.7],{0:'negative',1:'neutral',2:'positive'})
        from services.news_impact_service import NewsImpactService
        value.update(NewsImpactService().score(value,item['published_at']))
        db.save_sentiment(row['id'],'trained-version',digest,value)
        self.assertEqual(service.feed()['data'][0]['label'],'positive')
        predictor.predict.assert_not_called()
        predictor.status.return_value={'available':False,'model_version':None,'cache_signature':'changed-files'}
        self.assertIsNone(service.feed()['data'][0].get('label'))

    def test_complete_cache_avoids_loading_weights_on_refresh(self):
        import hashlib
        from services.news_impact_service import NewsImpactService
        upsert_holding('HPG',1,1);item=self.article(title='HPG công bố báo cáo')
        digest=hashlib.sha256(item['title'].encode()).hexdigest()
        row=dict(item,symbol='HPG',content='',content_hash=digest)
        id=db.upsert_article(row)
        value=SentimentPredictor.normalize([.1,.2,.7],{0:'negative',1:'neutral',2:'positive'});value.update(NewsImpactService().score(value,item['published_at']))
        db.save_sentiment(id,'verified-version',digest,value)
        db.save_feed_state('__sentiment_model__',{'cache_signature':'same-files','model_version':'verified-version'})
        predictor=SentimentPredictor()
        def status(load=True):
            if load:raise AssertionError('Weights must not be loaded for a complete cache')
            return {'available':False,'model_version':None,'cache_signature':'same-files'}
        predictor.status=Mock(side_effect=status)
        provider=Mock();provider.status.return_value={'available':True};provider.fetch_latest.return_value=[item]
        result=PortfolioNewsService(provider,predictor).refresh()
        self.assertTrue(result['available']);self.assertEqual(result['analyzed'],0)
        self.assertTrue(result['sentiment_available'])

    def test_predict_batch_preserves_order_empty_cleaning_and_inference_mode(self):
        import torch
        from types import SimpleNamespace
        predictor=SentimentPredictor();predictor._attempted=True;predictor.preprocessing_mode='clean_text_v1';predictor.word_segmentation=False;predictor.max_length=256;predictor.device='cpu';predictor.mapping={0:'negative',1:'neutral',2:'positive'}
        seen=[]
        def tokenize(texts,**kwargs):
            seen.extend(texts);self.assertEqual(kwargs['max_length'],256);self.assertTrue(kwargs['padding'])
            return {'input_ids':torch.ones((len(texts),3),dtype=torch.long)}
        def model(**kwargs):
            self.assertTrue(torch.is_inference_mode_enabled())
            return SimpleNamespace(logits=torch.tensor([[0.,1.,3.]]*len(kwargs['input_ids'])))
        predictor.tokenizer=tokenize;predictor.model=model
        values=predictor.predict_batch(['<p>HPG_tăng</p>','<br> _','PVD tăng'],batch_size=2)
        self.assertEqual(seen,['HPG tăng','PVD tăng'])
        self.assertEqual([x['label'] for x in values],['positive',None,'positive'])
        self.assertFalse(values[1]['classified'])

    def test_file_lock_is_exclusive_across_processes(self):
        from services.news_scheduler import ProcessFileLock
        path=self.tmp.name+'/leader.lock';lock=ProcessFileLock(path);self.assertTrue(lock.acquire())
        code='from services.news_scheduler import ProcessFileLock;import sys;x=ProcessFileLock(sys.argv[1]);print(x.acquire());x.release()'
        try:
            r=subprocess.run([sys.executable,'-c',code,path],capture_output=True,text=True,timeout=15)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('False',r.stdout)
        finally:lock.release()
        r=subprocess.run([sys.executable,'-c',code,path],capture_output=True,text=True,timeout=15)
        self.assertIn('True',r.stdout)

    def test_expired_scheduler_heartbeat_does_not_advertise_next_run(self):
        from datetime import timedelta
        state={'enabled':True,'leader_pid':123,'heartbeat_at':(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat(),'next_run_at':datetime.now(timezone.utc).isoformat()}
        db.scheduler_state(state)
        self.assertFalse(db.scheduler_state()['enabled'])
        self.assertIsNone(db.scheduler_state()['next_run_at'])

    def test_scheduler_repeats_without_overlapping_job(self):
        from services.news_scheduler import NewsScheduler
        calls=[]
        scheduler=NewsScheduler(seconds=.2)
        scheduler.collect=lambda:calls.append(time.monotonic())
        scheduler.start()
        try:
            end=time.time()+3
            while len(calls)<3 and time.time()<end:time.sleep(.05)
            self.assertGreaterEqual(len(calls),3)
            self.assertEqual(scheduler.scheduler.get_job('portfolio_news_refresh').max_instances,1)
        finally:scheduler.stop()
        self.assertIsNone(scheduler.lock.handle)


if __name__=='__main__':unittest.main()
