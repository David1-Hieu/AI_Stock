import os,sys,json,time,hashlib,re,unicodedata,html,csv
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[5];sys.path.insert(0,str(ROOT));OUT=Path(__file__).resolve().parents[1];HOLD=ROOT/'docs/verification/system-audit/config-selection-20261206/final-rss-holdout';(HOLD/'raw').mkdir(parents=True,exist_ok=True)
from dotenv import load_dotenv
load_dotenv(ROOT/'.env');os.environ.update(STOCK_ANALYZE_DB=str(OUT/'harvest.sqlite'),NEWS_RSS_RETRIES='0',NEWS_FETCH_LIMIT='500')
from database import init_db
init_db()
from services.rss_news_provider import MultiSourceRSSProvider,source_config
import requests
old=requests.get;calls=[];feedmap={f['url']:f['id'] for s in source_config() if s.get('enabled') for f in s.get('feeds',[]) if f.get('enabled') and f.get('verified')}
def get(url,*a,**kw):
 start=time.perf_counter();r=old(url,*a,**kw);name=feedmap[url];(HOLD/'raw'/f'{name}.xml').write_bytes(r.content);calls.append({'url':url,'feed_id':name,'status':r.status_code,'seconds':round(time.perf_counter()-start,3),'sha256':hashlib.sha256(r.content).hexdigest()});return r
requests.get=get
if '--rescreen' in sys.argv:
 raw=json.loads((HOLD/'raw-candidates.json').read_text(encoding='utf-8'));status=json.loads((OUT/'api/harvest.json').read_text(encoding='utf-8'))['provider_status'];print('Rescreen saved RSS snapshot; no HTTP',flush=True)
else:
 print('Harvest RSS without ML:',len(feedmap),'feeds',flush=True);provider=MultiSourceRSSProvider();rows=provider.fetch_latest([]);status=provider.status();requests.get=old
 raw=[{k:r.get(k) for k in ['title','source','published_at','url','feed_id','fetched_at']} for r in rows];(HOLD/'raw-candidates.json').write_text(json.dumps(raw,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'api/harvest.json').write_text(json.dumps({'collected_at':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'reserved_initial_count':0,'http_calls':calls,'provider_status':status,'normalized_candidates':len(raw)},ensure_ascii=False,indent=2),encoding='utf-8');print('Harvested',len(raw),'rows',[(c['feed_id'],c['status']) for c in calls],flush=True)
# Blind screening: no predictor or existing sentiment fields are read.
from services.news_urls import canonical_url
from ai.sentiment.preprocessing import clean_text
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from difflib import SequenceMatcher
import numpy as np
trainpath=Path('D:/Sentiment VietNam/final_dataset.csv');rawtrain=Path('D:/Sentiment VietNam/raw_dataset.csv')
with trainpath.open(encoding='utf-8-sig',newline='') as f:trainrows=list(csv.DictReader(f))
def norm(t):return re.sub(r'[^\w]+',' ',unicodedata.normalize('NFC',clean_text(t)).casefold(),flags=re.UNICODE).strip()
traintexts=[r['text'] for r in trainrows];tn=[norm(x) for x in traintexts];tset=set(tn);tidx={v:i for i,v in enumerate(tn)};urls=set()
with rawtrain.open(encoding='utf-8-sig',newline='') as f:
 dialect=csv.Sniffer().sniff(f.read(8192),delimiters=',;\t');f.seek(0)
 for r in csv.DictReader(f,dialect=dialect):
  try:urls.add(canonical_url(r.get('url')))
  except ValueError:pass
initial=json.loads((OUT/'api/initial.json').read_text(encoding='utf-8'));integration_url=canonical_url(initial['selected_rss']['url']) if initial.get('selected_rss') else None;integration_title=norm(initial.get('selected_title') or '')
prepared=[];decisions=[];seenurl={};seentitle={}
for r in raw:
 r=dict(r);r['id']='RSS-'+hashlib.sha256(canonical_url(r['url']).encode()).hexdigest()[:16].upper();r['title_normalized']=norm(r['title']);r['url_normalized']=canonical_url(r['url']);reason=None;match=None
 if r['url_normalized'] in seenurl:reason='duplicate_url_rss';match=seenurl[r['url_normalized']]
 elif r['title_normalized'] in seentitle:reason='duplicate_normalized_title_rss';match=seentitle[r['title_normalized']]
 elif r['url_normalized']==integration_url or r['title_normalized']==integration_title:reason='used_for_runtime_integration_check'
 elif r['url_normalized'] in urls:reason='url_seen_in_raw_training_corpus'
 elif r['title_normalized'] in tset:reason='normalized_title_seen_in_train_validation_union';match={'csv_index':tidx[r['title_normalized']],'title':traintexts[tidx[r['title_normalized']]]}
 seenurl.setdefault(r['url_normalized'],r['id']);seentitle.setdefault(r['title_normalized'],r['id'])
 if reason:decisions.append(dict(r,decision='excluded',reason=reason,match=match))
 else:prepared.append(r)
if prepared:
 vectorizer=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),lowercase=False,dtype=np.float32);matrix=vectorizer.fit_transform(tn+[r['title_normalized'] for r in prepared]);a=matrix[:len(tn)];b=matrix[len(tn):];similar=cosine_similarity(b,a);within=cosine_similarity(b,b);kept=[]
 for i,r in enumerate(prepared):
  candidates=np.argpartition(similar[i],-min(5,len(tn)))[-min(5,len(tn)):];best=max(candidates,key=lambda j:similar[i,j]);seq=max(candidates,key=lambda j:SequenceMatcher(None,r['title_normalized'],tn[j],autojunk=False).ratio());score=float(similar[i,best]);ratio=SequenceMatcher(None,r['title_normalized'],tn[seq],autojunk=False).ratio();reason=None;match=None
  if score>=.90 or ratio>=.90:
   j=int(best if score>=.90 else seq);reason='near_train_validation_title_review';match={'csv_index':j,'title':traintexts[j],'cosine':float(similar[i,j]),'sequence_ratio':SequenceMatcher(None,r['title_normalized'],tn[j],autojunk=False).ratio()}
  else:
   for j in kept:
    ratio2=SequenceMatcher(None,r['title_normalized'],prepared[j]['title_normalized'],autojunk=False).ratio()
    if float(within[i,j])>=.90 or ratio2>=.90:reason='near_rss_title_review';match={'id':prepared[j]['id'],'title':prepared[j]['title'],'cosine':float(within[i,j]),'sequence_ratio':ratio2};break
  if reason:decisions.append(dict(r,decision='quarantine_review',reason=reason,match=match))
  else:kept.append(i);decisions.append(dict(r,decision='eligible',reason='no_exact_or_threshold_near_match',match=None))
eligible=[d for d in decisions if d['decision']=='eligible'];eligible.sort(key=lambda x:(x['published_at'],x['id']));assert len({x['id'] for x in eligible})==len(eligible)
from collections import Counter
summary={'reserved_initial_count':0,'raw_rss_entries':sum(f.get('fetched',0) for f in status.get('feeds',[])),'normalized_candidates':len(raw),'eligible':len(eligible),'decisions':dict(Counter(d['reason'] for d in decisions)),'eligible_sources':dict(Counter(d['source'] for d in eligible)),'date_min':min((d['published_at'] for d in eligible),default=None),'date_max':max((d['published_at'] for d in eligible),default=None),'train_validation_union_rows':len(traintexts),'train_validation_split_original_ids_available':False,'reconstructed_validation_ids_available':True,'raw_training_urls_compared':len(urls),'near_match_rule':'casefold+NFC+clean_text+punctuation normalize; char_wb TFIDF3-5 cosine>=0.90 OR SequenceMatcher>=0.90 on top5cosine candidates; RSS compare all earlier eligible; quarantine, not presumed duplicate','limitations':['Original training-time split manifest absent; compare all9903 supplied final_dataset rows, not certified historical snapshot.','URL comparison uses raw_dataset URLs, a conservative superset of train/validation.','Near-duplicate thresholds and top5 candidate screen do not prove all semantic overlap absent.','Final labels unknown; no quality metric computed.'],'train_dataset_sha256':hashlib.sha256(trainpath.read_bytes()).hexdigest()}
(HOLD/'screening-decisions.json').write_text(json.dumps(decisions,ensure_ascii=False,indent=2),encoding='utf-8');(HOLD/'eligible.json').write_text(json.dumps(eligible,ensure_ascii=False,indent=2),encoding='utf-8');(HOLD/'screening-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'api/screening-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print('SCREEN',summary,flush=True)
