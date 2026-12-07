import json,hashlib,ast,re,html,unicodedata
from pathlib import Path
import pandas as pd
from underthesea import word_tokenize
from importlib.metadata import version
from transformers import AutoTokenizer
ROOT=Path(r'D:\Graduate project\Graduate project');OUT=Path(__file__).resolve().parents[1]
paths={'train':Path('D:/2_0_model_prototyping_ipynb (1).ipynb'),'eda':Path('D:/Sentiment VietNam/outputs_text_eda/text_preprocessing_eda.ipynb'),'dataset':Path('D:/Sentiment VietNam/final_dataset.csv')}
train=json.loads(paths['train'].read_text(encoding='utf-8'));eda=json.loads(paths['eda'].read_text(encoding='utf-8'));dataset=pd.read_csv(paths['dataset'],encoding='utf-8-sig');sample=json.loads((OUT/'api/sample.json').read_text(encoding='utf-8'));i=sample['csv_data_index'];title=sample['text']
namespace={'pd':pd,'re':re,'html':html,'unicodedata':unicodedata};tree=ast.parse(''.join(eda['cells'][8]['source']));nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='clean_text' or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id.endswith('_PATTERN') for t in n.targets)];exec(compile(ast.Module(body=nodes,type_ignores=[]),'<EDAcell8>','exec'),namespace)
raw=pd.read_csv('D:/Sentiment VietNam/raw_dataset.csv',sep=None,engine='python',encoding='utf-8-sig',dtype=str,keep_default_na=False);matches=[n for n,(s,l) in enumerate(zip(raw['title'],raw['label'])) if namespace['clean_text'](s)==title and int(l)==sample['label']];assert matches
# Execute exactly the relevant cell assignment, on two selected rows, without notebook pip/Trainer/CSV mutations.
df=dataset.loc[[0,i]].copy();segment_source='\n'.join(l for l in ''.join(train['cells'][8]['source']).splitlines() if not l.startswith('!'));ns={'df':df};exec(compile(segment_source,'<traincell8 selected rows>','exec'),ns);seg=ns['df'].loc[i,'text'];first=ns['df'].loc[0,'text'];tokenizer=AutoTokenizer.from_pretrained(str(ROOT/'ai/sentiment/models/phobert_finetuned'),local_files_only=True);funcs=[n for n in ast.parse(''.join(train['cells'][13]['source'])).body if isinstance(n,ast.FunctionDef) and n.name=='tokenizer_function'];scope={'tokenizer':tokenizer,'text_col':'text'};exec(compile(ast.Module(body=funcs,type_ignores=[]),'<traincell13 tokenizer function>','exec'),scope);tokens=scope['tokenizer_function']({'text':[seg]})
record={'source_hashes':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()},'sample':sample,'raw_csv_data_indices':matches,'raw_csv_lines':[n+2 for n in matches],'raw_text':raw.iloc[matches[0]]['title'],'eda_cleaned':namespace['clean_text'](raw.iloc[matches[0]]['title']),'eda_export_column':'text_clean renamed text; label unchanged; cell24','csv_text':title,'train_after_word_tokenize':seg,'train_tokenizer_text':seg,'candidate_train_input_ids':tokens['input_ids'][0],'candidate_train_attention_mask':tokens['attention_mask'][0],'train_replay_scope':'Only supplied notebook cell8 assignment on rows0/1210 + cell13 tokenizer function with deployed local tokenizer; not retraining or proof of checkpoint lineage.','underthesea_replay_version':version('underthesea'),'first_row_replayed':first,'first_row_recorded_head':'Fed hạ lãi_suất : Kênh đầu_tư nào hấp_dẫn ?','first_row_matches_recorded_output':first=='Fed hạ lãi_suất : Kênh đầu_tư nào hấp_dẫn ?','checkpoint_link_verified':False,'evaluation_partition':{'name':'test_dataset','recorded_count':1981,'used_as_eval_dataset_during_training':True,'evaluation_each_epoch':True,'load_best_model_at_end':True,'independent_test':False,'macro_f1_allowed_as_independent':False}}
cells={}
for role,nb,indices in [('eda',eda,[8,10,24]),('train',train,[5,6,8,9,11,12,13,14,17,19,20,22])]:
 cells[role]=[]
 for n in indices:
  c=nb['cells'][n];outs=[]
  for o in c.get('outputs',[]):
   if o.get('text'):outs.append(''.join(o['text']))
   if o.get('data',{}).get('text/plain'):outs.append(''.join(o['data']['text/plain']))
   if n==17 and o.get('data',{}).get('text/html'):outs.append(''.join(o['data']['text/html'])[:5000])
  cells[role].append({'cell_index_zero_based':n,'source':''.join(c['source']),'execution_count':c.get('execution_count'),'outputs':outs})
record['notebook_evidence']=cells;(OUT/'api/trace.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8');print('CSV:',title,flush=True);print('TRAIN:',seg,flush=True);print('Train candidate tokens',len(tokens['input_ids'][0]),'matches head output',record['first_row_matches_recorded_output'],flush=True)
