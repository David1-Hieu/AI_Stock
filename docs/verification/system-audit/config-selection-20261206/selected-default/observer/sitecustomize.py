import os,json,time,threading,functools,inspect
from pathlib import Path
import ai.sentiment.predictor as mod
OUT=Path(os.environ['PHOBERT_AUDIT_OUT']);events=[];lock=threading.RLock()
def emit(kind,**data):
 with lock:
  events.append(dict(kind=kind,pid=os.getpid(),**data));(OUT/'api/runtime-trace.json').write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding='utf-8')
original_load=mod.SentimentPredictor._load
original_prepare=mod.prepare_text
def prepare(text,mode,segment):
 result=original_prepare(text,mode,segment);emit('prepare_text',mode=mode,segment=segment,original=text,**result);return result
mod.prepare_text=prepare
def load(self):
 if self._attempted:return original_load(self)
 import torch
 old_torch_load=torch.load
 @functools.wraps(old_torch_load)
 def observed_load(path,*a,**kw):
  emit('torch.load',path=str(Path(path).resolve()),weights_only=kw.get('weights_only'),map_location=str(kw.get('map_location')));return old_torch_load(path,*a,**kw)
 torch.load=observed_load
 try:result=original_load(self)
 finally:torch.load=old_torch_load
 if self.model is not None:
  emit('loaded',status=self.status(load=False),max_length=self.max_length,mapping=self.mapping,tokenizer_class=type(self.tokenizer).__name__,tokenizer_path=self.tokenizer.name_or_path,model_training=self.model.training)
  cls=type(self.tokenizer);original_call=cls.__call__
  def token_call(tokenizer,texts,*a,**kw):
   output=original_call(tokenizer,texts,*a,**kw)
   if tokenizer is self.tokenizer:
    emit('tokenizer_call',route='rss' if any('portfolio_news_service.py' in f.filename for f in inspect.stack()) else 'manual',texts=texts,input_ids=output['input_ids'].tolist(),attention_mask=output['attention_mask'].tolist(),max_length=kw.get('max_length'),padding=kw.get('padding'),truncation=kw.get('truncation'),untruncated_lengths=[len(tokenizer.encode(t,add_special_tokens=True,truncation=False)) for t in texts],input_shape=list(output['input_ids'].shape),actual_nonpadding_lengths=output['attention_mask'].sum(dim=1).tolist())
   return output
  cls.__call__=token_call
 return result
mod.SentimentPredictor._load=load
