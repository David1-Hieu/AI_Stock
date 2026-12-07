import hashlib
import logging
import threading
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from services.news_urls import canonical_url
from database import get_holdings
from database import news as db
from ai.sentiment import get_sentiment_predictor
from ai.sentiment.predictor import SentimentPredictor
from services.news_provider import get_news_provider
from services.news_matcher import StockNewsMatcher
from services.news_impact_service import NewsImpactService, parse_time
logger=logging.getLogger(__name__)
_REFRESH_LOCK=threading.Lock()

def public_article(item):
    result = {k:v for k,v in item.items() if k not in {"content_hash","content"}}
    result["summary"] = str(result.get("summary") or "")[:1500]
    for key in ["published_at","fetched_at"]:
        if result.get(key):result[key]=parse_time(result[key]).astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    return result

class PortfolioNewsService:
    def __init__(self,provider=None,predictor=None,matcher=None):
        self.provider=provider or get_news_provider()
        self.predictor=predictor or get_sentiment_predictor()
        self.matcher=matcher or StockNewsMatcher()
        self.impact=NewsImpactService()
    def model_status(self):
        return self.predictor.status(load=False) if isinstance(self.predictor,SentimentPredictor) else self.predictor.status()
    def symbols(self): return [h['symbol'] for h in get_holdings() if h['quantity']>0]
    def refresh(self, trigger="manual"):
        import time,uuid
        status=self.provider.status()
        if not status.get('available') and not status.get('retryable'):return {**status,"processed":0}
        if not _REFRESH_LOCK.acquire(blocking=False):return {"available":True,"busy":True,"processed":0}
        owner=uuid.uuid4().hex
        acquired=False
        stopped=threading.Event()
        started=time.perf_counter()
        try:
            acquired=db.collection_lock(owner)
            if not acquired:return {"available":True,"busy":True,"processed":0}
            def heartbeat():
                while not stopped.wait(10):
                    try:
                        if not db.renew_collection(owner):break
                    except Exception:logger.warning("News collection heartbeat delayed")
            keeper=threading.Thread(target=heartbeat,daemon=True);keeper.start()
            db.start_run(owner,trigger)
            symbols=self.symbols()
            stats={"fetched":0,"matched":0,"new_articles":0,"analyzed":0,"alerts_created":0,"duplicates_skipped":0,"processed":0,"rejected":0}
            if not symbols and getattr(self.provider,'collect_when_empty',False) is not True:
                result={**status,**stats};db.finish_run(owner,'empty_portfolio',result);return result
            try:items=self.provider.fetch_latest(symbols)
            except Exception as exc:
                logger.warning("News provider failed type=%s",type(exc).__name__)
                result={"available":False,"reason":"news_provider_error",**stats};db.finish_run(owner,'failed',result);return result
            provider_status=self.provider.status()
            if not provider_status.get('available'):
                result={**provider_status,**stats};db.finish_run(owner,'failed',result);return result
            ingestion=db.store_catalog(items)
            stats.update(ingestion)
            # Include saved catalog so adding a position can classify saved news even on HTTP 304.
            catalog=db.catalog()
            invalid_items=[x for x in items if not x.get('url') or urlsplit(str(x.get('url'))).scheme not in {'http','https'}]
            candidates=catalog+invalid_items
            status=self.model_status()
            pending={}
            matched_keys=set()
            for item in candidates:
                try:
                    if not all(item.get(k) for k in ['external_id','title','source','published_at']):raise ValueError('Missing news identity')
                    published=parse_time(item['published_at'])
                    if published>datetime.now(timezone.utc):raise ValueError('Future article')
                    matches=self.matcher.match(item,symbols)
                    if not matches:continue
                    key=item.get('canonical_id') or item['external_id']
                    matched_keys.add(key)
                    content_hash=hashlib.sha256(str(item['title']).encode()).hexdigest()
                    for symbol in matches:
                        row={k:str(item.get(k) or '') for k in ['external_id','title','summary','content','source']}
                        url=item.get('url') or None
                        if url and (urlsplit(url).scheme not in {'http','https'} or not urlsplit(url).netloc):url=None
                        row['external_id']=canonical_url(url) if url else row['external_id']
                        row.update(symbol=symbol,url=url,published_at=published.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),fetched_at=item.get('fetched_at') or datetime.now(timezone.utc).isoformat(),content_hash=content_hash)
                        existing=db.find_article(row['source'],row['external_id'],symbol)
                        stats['duplicates_skipped' if existing else 'new_articles']+=1
                        news_id=db.upsert_article(row)
                        pending.setdefault(content_hash,{'title':row['title'],'links':[]})['links'].append((news_id,symbol,row['published_at']))
                        stats['processed']+=1
                except Exception as exc:
                    stats['rejected']+=1;logger.warning('News article processing failed type=%s',type(exc).__name__)
            stats['matched']=len(matched_keys)
            cached_model=db.feed_state('__sentiment_model__')
            if not status.get('model_version') and status.get('cache_signature') and cached_model.get('cache_signature')==status['cache_signature']:
                status=dict(status,model_version=cached_model.get('model_version'),cached_results=True)
            for hash_value,group in pending.items():
                group['result']=db.sentiment_for_content(status['model_version'],hash_value) if status.get('model_version') else None
            # Do not load weights just to discover that every title is cached.
            if any(group.get('result') is None for group in pending.values()):
                loaded_status=self.predictor.status()
                if loaded_status.get('available'):
                    status=loaded_status
                    if status.get('cache_signature'):db.save_feed_state('__sentiment_model__',status)
                    for hash_value,group in pending.items():group['result']=db.sentiment_for_content(status['model_version'],hash_value)
                elif not status.get('cached_results'):
                    status=loaded_status
            if status.get('available') or status.get('cached_results'):
                missing=[(key,group) for key,group in pending.items() if group.get('result') is None]
                size=max(1,min(int(__import__('os').getenv('SENTIMENT_BATCH_SIZE','2')),8))
                if status.get('available'):
                    for offset in range(0,len(missing),size):
                        chunk=missing[offset:offset+size]
                        try:
                            if isinstance(self.predictor,SentimentPredictor):
                                results=self.predictor.predict_batch([group['title'] for _,group in chunk],batch_size=size)
                            else:results=[self.predictor.predict(group['title']) for _,group in chunk]
                            for (_,group),value in zip(chunk,results):group['result']=value;stats['analyzed']+=1
                        except Exception as exc:
                            stats['sentiment_errors']=stats.get('sentiment_errors',0)+len(chunk)
                            logger.warning('News inference failed type=%s',type(exc).__name__)
                for hash_value,group in pending.items():
                    result=group.get('result')
                    if not result or result.get('classified') is False:continue
                    for news_id,symbol,published_at in group['links']:
                        if not db.get_sentiment(news_id,status['model_version'],hash_value):
                            value=dict(result,**self.impact.score(result,published_at))
                            db.save_sentiment(news_id,status['model_version'],hash_value,value)
                        stats['alerts_created']+=int(bool(db.save_alert(news_id,symbol,dict(result,**self.impact.score(result,published_at)))))
            if not provider_status.get('partial'):db.record_success(provider_status.get('provider','news'))
            result={**provider_status,**stats,'fetched':provider_status.get('fetched',len(items)),'available':True,'sentiment_available':bool(status.get('available') or status.get('cached_results')),'elapsed_seconds':round(time.perf_counter()-started,3),'run_id':owner,'trigger':trigger}
            db.finish_run(owner,'partial' if provider_status.get('partial') else 'success',result)
            return result
        except Exception as exc:
            logger.exception('News collection failed type=%s',type(exc).__name__)
            if acquired:db.finish_run(owner,'failed',{'reason':type(exc).__name__,'elapsed_seconds':round(time.perf_counter()-started,3)})
            return {'available':False,'reason':'news_collection_failed','processed':0}
        finally:
            stopped.set()
            if acquired:db.release_collection(owner)
            _REFRESH_LOCK.release()
    def feed(self,symbol=None):
        symbols=[symbol] if symbol else self.symbols()
        # Re-index saved RSS when holdings change; no network or inference here.
        saved_catalog=db.catalog()
        for saved in saved_catalog:
            for matched in self.matcher.match(saved,symbols):
                identity=canonical_url(saved['url'])
                if not db.find_article(saved['source'],identity,matched):
                    row={k:str(saved.get(k) or '') for k in ['title','summary','source']}
                    row.update(external_id=identity,symbol=matched,url=saved['url'],content='',published_at=saved['published_at'],fetched_at=saved.get('fetched_at') or datetime.now(timezone.utc).isoformat(),content_hash=hashlib.sha256(row['title'].encode()).hexdigest())
                    db.upsert_article(row)
        status=self.model_status()
        cached_model=db.feed_state('__sentiment_model__')
        if not status.get('model_version') and status.get('cache_signature') and cached_model.get('cache_signature')==status['cache_signature']:
            status=dict(status,model_version=cached_model.get('model_version'),cached_results=True)
        items=[];distribution={"positive":0,"neutral":0,"negative":0,"unclassified":0}
        for row in db.articles(symbols):
            if row['symbol'] not in self.matcher.match({k:row.get(k) for k in ['title','summary','content']},[row['symbol']]):continue
            item=public_article(row)
            result=db.get_sentiment(row['id'],status['model_version'],row['content_hash']) if status.get('model_version') else None
            if result:
                # Recompute decay at read time; stale articles cannot retain fresh impact scores.
                result.update(self.impact.score(result,row['published_at']))
                item.update({k:result[k] for k in ['label','positive_prob','neutral_prob','negative_prob','confidence','sentiment_score','impact_score','severity','model_version','analyzed_at']})
                distribution[result['label']]+=1
            else: distribution['unclassified']+=1
            items.append(item)
        grouped={}
        for item in items:
            key=canonical_url(item['url']) if item.get('url') else str(item['id'])
            if key not in grouped:grouped[key]=dict(item,symbols=[item['symbol']])
            elif item['symbol'] not in grouped[key]['symbols']:grouped[key]['symbols'].append(item['symbol'])
        items=list(grouped.values())
        catalog_by_url={canonical_url(x['url']):x for x in saved_catalog if x.get('url')}
        for item in items:
            item['related_symbols']=item['symbols']
            item['original_url']=item.get('url')
            saved=catalog_by_url.get(canonical_url(item['url'])) if item.get('url') else None
            if saved:
                item['provenance']=saved.get('provenance',[])
                item['possible_duplicate_of']=saved.get('possible_duplicate_of')

        distribution={k:sum((i.get('label') or 'unclassified')==k for i in items) for k in distribution}
        return {"holding_symbols":symbols,"catalog_total":db.catalog_count(),"total":len(items),"collection_running":db.collection_running(),"collection_runs":db.recent_runs(),"scheduler":db.scheduler_state(),**self.provider.status(),"last_success_at":db.last_success(self.provider.status().get('provider','news')),"data":items,"sentiment_status":status,"distribution":distribution,
                "high_impact":[x for x in items if x.get('severity') in {'HIGH','CRITICAL'}],"alerts":[a for a in db.alerts(symbols) if any(x["id"]==a["news_id"] and x.get("model_version")==status.get("model_version") and x.get("severity")==a["severity"] for x in items)]}
    def context(self,news_id=None,symbol=None):
        feed=self.feed(symbol)
        context={"available":feed['available'],"reason":feed.get('reason'),"sentiment_distribution":feed['distribution'],"articles":feed['data'][:5],"high_impact_alerts":feed['alerts'][:5]}
        if news_id is not None:
            row=db.article(news_id)
            if row:context['selected_article']=next((x for x in self.feed(row['symbol'])['data'] if x['id']==news_id),public_article(row))
        return context
