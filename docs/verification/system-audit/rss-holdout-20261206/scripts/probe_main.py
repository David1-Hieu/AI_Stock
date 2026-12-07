import json,time,requests,sqlite3
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];base='http://127.0.0.1:5000';init=json.loads((OUT/'api/initial.json').read_text(encoding='utf-8'));title=init['selected_title'];assert title
records=[]
def call(name,method,path,body=None):
 start=time.perf_counter();r=requests.request(method,base+path,json=body,timeout=200);d=r.json();records.append({'case':name,'status':r.status_code,'seconds':round(time.perf_counter()-start,3),'response':d});(OUT/'api/main-flows.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');print(name,r.status_code,records[-1]['seconds'],flush=True);assert r.status_code==200;return d
status=call('status','GET','/api/ai/sentiment/status');assert status['loaded'] and status['checkpoint_sha256']=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9' and status['word_segmentation']
manual=call('manual','POST','/api/ai/sentiment/predict',{'text':title});refresh=call('rss-refresh','POST','/api/portfolio/news/refresh',{});feed=call('rss-feed','GET','/api/portfolio/news');rows=[r for r in feed.get('data',[]) if r['title']==title];assert rows,'Selected RSS not returned';assert all(r['label']==manual['label'] for r in rows)
trace=json.loads((OUT/'api/live-runtime-trace.json').read_text(encoding='utf-8'));loaded=next(x for x in trace if x['kind']=='loaded');assert loaded['pid']==json.loads((OUT/'api/main-runtime.json').read_text(encoding='utf-8'))['pid'];assert loaded['underthesea']=='8.3.0' and loaded['max_length']==256 and loaded['model_training'] is False;assert Path(loaded['tokenizer_path']).is_dir()
found={}
for e in trace:
 if e['kind']=='tokenizer_call':
  for i,t in enumerate(e['texts']):found[e['route']]={'text':t,'ids':e['input_ids'][i],'mask':e['attention_mask'][i],'content_ids':[v for v,m in zip(e['input_ids'][i],e['attention_mask'][i]) if m]}
assert set(found)=={'rss','manual'},found;assert found['rss']['text']==found['manual']['text'] and found['rss']['content_ids']==found['manual']['content_ids']
with sqlite3.connect('file:'+init['db'].replace('\\','/')+'?mode=ro',uri=True) as c:
 c.row_factory=sqlite3.Row;cache=[dict(r) for r in c.execute('select a.id,a.title,a.published_at,s.model_version,s.label,s.analyzed_at from news_articles a join news_sentiments s on a.id=s.news_id where a.title=? and s.model_version=?',(title,status['model_version']))]
assert cache
proof={'web_url':base,'loaded_from_actual_web_process':loaded,'same_title':title,'rss_source':init['selected_rss'],'manual_label':manual['label'],'rss_labels':[r['label'] for r in rows],'paths':found,'content_tokens_equal':True,'mask_nonpadding_equal':True,'full_vectors_equal':found['rss']['ids']==found['manual']['ids'] and found['rss']['mask']==found['manual']['mask'],'cache_rows_new_config':cache,'rss_refresh_analyzed':refresh.get('analyzed'),'rss_cached_results_current_version':True,'note':'Live configured RSS and personal catalog, not final evaluation labels. EOD/RSS background schedulers continue as configured; no market call initiated by this sentiment probe.'};(OUT/'api/live-proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS actual web process',loaded['pid'],loaded['underthesea'],manual['label'],'contenttokens',len(found['manual']['content_ids']),flush=True)
