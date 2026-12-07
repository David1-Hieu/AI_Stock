import os,json,sys,time,threading,functools,inspect
from pathlib import Path
from importlib.metadata import version
import ai.sentiment.predictor as mod
OUT=Path(os.environ['PHOBERT_AUDIT_OUT']); sample=json.loads((OUT/'api/initial.json').read_text(encoding='utf-8'))['selected_title'];events=[];lock=threading.RLock();prepared=set();count=0

def emit(kind,**data):
 with lock:
  events.append(dict(kind=kind,pid=os.getpid(),**data));(OUT/'api/live-runtime-trace.json').write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding='utf-8')
original_prepare=mod.prepare_text

def prepare(text,mode,segment):
 result=original_prepare(text,mode,segment)
 if text==sample:
  prepared.add(result['tokenizer_text']);emit('prepare_text',original=text,mode=mode,segment=segment,**result)
 return result
mod.prepare_text=prepare
original_load=mod.SentimentPredictor._load

def load(self):
 if self._attempted:return original_load(self)
 result=original_load(self)
 if self.model is not None:
  emit('loaded',status=self.status(load=False),python=sys.executable,cwd=str(Path.cwd()),underthesea=version('underthesea'),max_length=self.max_length,tokenizer_class=type(self.tokenizer).__name__,tokenizer_path=self.tokenizer.name_or_path,model_training=self.model.training,checkpoint_path=str(self._path(os.getenv('SENTIMENT_MODEL_PATH',mod.DEFAULT_MODEL)).resolve()))
  cls=type(self.tokenizer);original_call=cls.__call__
  def token_call(tokenizer,texts,*a,**kw):
   output=original_call(tokenizer,texts,*a,**kw)
   if tokenizer is self.tokenizer:
    selected=[i for i,t in enumerate(texts) if t in prepared]
    if selected:
     emit('tokenizer_call',route='rss' if any('portfolio_news_service.py' in f.filename for f in inspect.stack()) else 'manual',texts=[texts[i] for i in selected],input_ids=[output['input_ids'][i].tolist() for i in selected],attention_mask=[output['attention_mask'][i].tolist() for i in selected],max_length=kw.get('max_length'),truncation=kw.get('truncation'),padding=kw.get('padding'))
   return output
  cls.__call__=token_call
 return result
mod.SentimentPredictor._load=load
