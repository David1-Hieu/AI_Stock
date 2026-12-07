import os,sys,json,time,hashlib,platform,gc,unicodedata,re
from pathlib import Path
from importlib.metadata import version
ROOT=Path(__file__).resolve().parents[5];sys.path.insert(0,str(ROOT));OUT=Path(__file__).resolve().parents[1]
os.environ.update(SENTIMENT_DEVICE='cpu',SENTIMENT_CPU_THREADS='2',SENTIMENT_WORD_SEGMENTATION='false',SENTIMENT_MODEL_PATH=str(ROOT/'ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth'))
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report,confusion_matrix,f1_score
from ai.sentiment.predictor import get_sentiment_predictor
DATA=Path('D:/Sentiment VietNam/final_dataset.csv');df=pd.read_csv(DATA,encoding='utf-8-sig');df['text']=df['text'].astype(str)
train,val=train_test_split(df,test_size=.2,stratify=df['label'],random_state=42)
labels=['negative','neutral','positive'];mapping={i:n for i,n in enumerate(labels)};rev={v:k for k,v in mapping.items()}
def norm(s):return re.sub(r'\s+',' ',unicodedata.normalize('NFC',s).casefold()).strip()
th={hashlib.sha256(norm(x).encode()).hexdigest() for x in train.text};vh={hashlib.sha256(norm(x).encode()).hexdigest() for x in val.text}
manifest={'dataset_path':str(DATA),'sha256':hashlib.sha256(DATA.read_bytes()).hexdigest(),'n':len(df),'split':'Reconstructed supplied notebook stratified .2 seed42; NOT independent test or certified historical split','train_indices':train.index.tolist(),'validation_indices':val.index.tolist(),'validation_support':{mapping[int(k)]:int(v) for k,v in val.label.value_counts().items()},'normalized_train_validation_exact_overlap':len(th&vh),'near_duplicates_not_certified_absent':True,'rss_final_evaluation_set_used':False,'versions':{n:version(n) for n in ['torch','transformers','underthesea','scikit-learn','pandas']},'python':sys.version}
(OUT/'api/split.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print('split',len(train),len(val),manifest['validation_support'],flush=True)
p=get_sentiment_predictor();print('loading checkpoint',flush=True);status=p.status();assert status['available'],status;assert status['checkpoint_sha256']=='1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9';print('loaded',status,flush=True)
results={'scope':'Deployment configuration selection on reconstructed validation; not independent quality estimate. Same weight tensors/model/tokenizer, CPU2, eval/inference, max256, batch8, order, labels, cleaner; only segmentation switch differs. No application or persistent classification cache used.','runtime_before_experiment':status,'versions':manifest['versions'],'modes':{}}
for enabled in [False,True]:
 name='underthesea_on' if enabled else 'underthesea_off';p.word_segmentation=enabled;preds=[];rows=[];started=time.perf_counter();print('mode',name,flush=True)
 for offset in range(0,len(val),64):
  chunk=val.iloc[offset:offset+64];values=p.predict_batch(chunk.text.tolist(),batch_size=8)
  for (idx,row),value in zip(chunk.iterrows(),values):
   pred=rev[value['label']];preds.append(pred);rows.append({'csv_index':int(idx),'text':row['text'],'gold':int(row['label']),'predicted':pred,'probabilities':{n:value[n+'_prob'] for n in labels}})
  if (offset//64)%2==0 or offset+64>=len(val):print(name,min(offset+64,len(val)),'/',len(val),'seconds',round(time.perf_counter()-started,2),flush=True)
 report=classification_report(val.label.tolist(),preds,labels=[0,1,2],target_names=labels,output_dict=True,zero_division=0);r={'word_segmentation':enabled,'macro_f1':f1_score(val.label.tolist(),preds,labels=[0,1,2],average='macro',zero_division=0),'classification_report':report,'confusion_matrix':confusion_matrix(val.label.tolist(),preds,labels=[0,1,2]).tolist(),'confusion_matrix_labels':labels,'seconds':round(time.perf_counter()-started,3),'wrong':sum(x['gold']!=x['predicted'] for x in rows)};results['modes'][name]=r;(OUT/'api'/f'{name}-predictions.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'api/metrics.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print('RESULT',name,r,flush=True)
print('FINISHED',flush=True)
