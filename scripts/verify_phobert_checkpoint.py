"""New checkpoint audit: real inference, reconstructed test split, isolated DB."""
import sys,os,json,csv,ast,hashlib,tempfile,gc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
import torch
torch.set_num_threads(2)
from sklearn.model_selection import train_test_split
from unittest.mock import patch,Mock
from ai.sentiment.predictor import get_sentiment_predictor
from ai.sentiment.preprocessing import clean_text,prepare_text
from services.cafef_news_provider import CafeFRSSNewsProvider
from services.news_matcher import StockNewsMatcher
out=ROOT/'docs/verification/phobert-new';out.mkdir(exist_ok=True,parents=True)
source=Path(r'D:\Sentiment VietNam\final_dataset.csv')
rows=list(csv.DictReader(source.open(encoding='utf-8-sig')))
_,test=train_test_split(rows,test_size=.2,stratify=[x['label'] for x in rows],random_state=42)
samples=[next(x for x in test if x['label']==str(i)) for i in range(3)]
# Execute only the original cleaning constants and function AST, no notebook I/O.
notebook=Path(r'D:\Sentiment VietNam\outputs_text_eda\text_preprocessing_eda.ipynb')
cell=''.join(json.loads(notebook.read_text(encoding='utf8'))['cells'][8]['source']);tree=ast.parse(cell)
nodes=[]
for node in tree.body:
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id.endswith('_PATTERN') for t in node.targets):nodes.append(node)
 if isinstance(node,ast.FunctionDef) and node.name=='clean_text':nodes.append(node)
import html,re,unicodedata,pandas as pd
ns={'html':html,'re':re,'unicodedata':unicodedata,'pd':pd};exec(compile(ast.Module(body=nodes,type_ignores=[]),'notebook-clean','exec'),ns)
probes=[x['text'] for x in samples]+['&lt;b&gt;HPG&lt;/b&gt; lợi_nhuận!!! https://x.vn a@b.vn','<br> _']
assert all(clean_text(x)==ns['clean_text'](x) for x in probes)
provider=CafeFRSSNewsProvider()
with patch.dict(os.environ,{'CAFEF_RSS_URLS':'https://cafef.vn/thi-truong-chung-khoan.rss,https://cafef.vn/doanh-nghiep.rss'}):articles=provider.fetch_latest([])
matcher=StockNewsMatcher();real=next((a for a in articles if matcher.match(a,['HPG','PVD','FPT','ACB','MBB','VCB','SSI'])),None)
texts=[x['text'] for x in samples]+[probes[-2],'<br> _']+([real['title']] if real else [])
report={'dataset_sha256':hashlib.file_digest(source.open('rb'),'sha256').hexdigest(),'test_split':'reconstructed from supplied final_dataset.csv, test_size=.2, stratify labels, random_state42; checkpoint run dataset identity not independently proven','notebook_clean_parity':True,'rss_status':provider.status(),'real_article':real,'samples':samples,'modes':{}}
from app import create_app
from database import init_db,upsert_holding
from services.portfolio_news_service import PortfolioNewsService
from database import news as db
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}):
 init_db();client=create_app().test_client()
 for segmented in [False,True]:
  with patch.dict(os.environ,{'SENTIMENT_WORD_SEGMENTATION':str(segmented).lower()}):
   p=get_sentiment_predictor();assert p.status()['available'],p.status();result=[]
   for text in texts:
    trace=prepare_text(text,p.preprocessing_mode,p.word_segmentation)
    response=client.post('/api/ai/sentiment/predict',json={'text':text});assert response.status_code==200,response.get_json()
    item={'original':text,**trace,'api':response.get_json()}
    if trace['tokenizer_text']:
     encoded=p.tokenizer(trace['tokenizer_text'],return_tensors='pt',truncation=True,max_length=256)
     with torch.inference_mode():logits=p.model(**encoded).logits[0].tolist()
     item.update(logits=logits,reference_label=p.mapping[max(range(3),key=lambda i:logits[i])],token_ids=encoded['input_ids'][0].tolist())
     assert item['reference_label']==item['api']['label']
    else:assert item['api']['classified'] is False
    result.append(item)
   # Real model through portfolio service; real RSS title if any, otherwise clearly synthetic.
   article=real or {'external_id':'verification-only','title':'HPG công bố lợi nhuận tăng trưởng.','source':'Synthetic test ONLY','url':'https://example.com/verification','published_at':'2026-11-20T00:00:00+00:00'}
   article=dict(article);article['external_id']=article['url']
   symbols=matcher.match(article,['HPG','PVD','FPT','ACB','MBB','VCB','SSI']) or ['HPG']
   for s in symbols:upsert_holding(s,1,1)
   fake=Mock();fake.status.return_value={'available':True,'provider':'verification_replay'};fake.fetch_latest.return_value=[article]
   service=PortfolioNewsService(provider=fake,predictor=p)
   with patch('routes.intelligence.PortfolioNewsService',return_value=service):
    before=client.get('/api/portfolio/news').get_json();
    if segmented:assert all(not x.get('label') for x in before['data'])
    refresh=client.post('/api/portfolio/news/refresh').get_json();feed=client.get('/api/portfolio/news').get_json()
   assert feed['data'] and all(x.get('model_version')==p.version for x in feed['data'] if x.get('label'))
   repeat=service.refresh();assert repeat['analyzed']==0
   report['modes'][str(segmented).lower()]={'status':p.status(),'traces':result,'portfolio_before':before,'portfolio_refresh':refresh,'portfolio_feed':feed,'repeat_refresh':repeat}
   (out/'inference-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
 # switching back must not show labels cached for the other pipeline
 assert report['modes']['false']['status']['model_version']!=report['modes']['true']['status']['model_version']
 assert report['modes']['true']['portfolio_refresh']['analyzed']>=1
print('PASS new checkpoint: notebook clean parity, labeled samples both modes, reference logits/API parity, real portfolio model, cache mode isolation, empty cleaned input',flush=True)
