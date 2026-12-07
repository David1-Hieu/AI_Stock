"""Durable shared chat. Fast local turns finish inline; generation survives navigation."""
import uuid,hashlib,threading,time
from services.analysis_jobs import connection,encode,decode,now
from database import get_db_path,use_database
from services.news_scheduler import ProcessFileLock
from agent.global_chat import resolve,result
from services.chat_audit import audit


def initialize():
 with connection() as c:c.executescript("""CREATE TABLE IF NOT EXISTS chat_conversations(id TEXT PRIMARY KEY,state_json TEXT NOT NULL DEFAULT '{}',created_at TEXT);
 CREATE TABLE IF NOT EXISTS chat_global_turns(id TEXT PRIMARY KEY,conversation_id TEXT,request_key TEXT,user_text TEXT,status TEXT,response_json TEXT,created_at TEXT,finished_at TEXT,UNIQUE(conversation_id,request_key));
 CREATE TABLE IF NOT EXISTS chat_analysis_watches(conversation_id TEXT,job_id TEXT,symbol TEXT,PRIMARY KEY(conversation_id,job_id));""")

def create():
 initialize();key=uuid.uuid4().hex
 with connection() as c:c.execute('INSERT INTO chat_conversations VALUES(?,?,?)',(key,'{}',now()))
 return key

def read(key):
 initialize()
 with connection() as c:
  row=c.execute('SELECT * FROM chat_conversations WHERE id=?',(key,)).fetchone()
  if not row:return None
  turns=[dict(r) for r in c.execute('SELECT * FROM chat_global_turns WHERE conversation_id=? ORDER BY created_at,rowid',(key,))]
  watches=[]
  if c.execute("SELECT 1 FROM sqlite_master WHERE name='analysis_jobs'").fetchone():
   watches=[dict(r) for r in c.execute('SELECT j.id,j.symbol,j.state,j.price_date,j.errors_json FROM chat_analysis_watches w JOIN analysis_jobs j ON j.id=w.job_id WHERE w.conversation_id=?',(key,))]
 for turn in turns:
  if turn['status']=='running':
   lock=ProcessFileLock(str(get_db_path())+'.chat-turn-'+turn['id']+'.lock')
   if lock.acquire():
    try:
     response={**(decode(turn['response_json']) or {}),'success':False,'answer':'Tác vụ chat bị gián đoạn khi backend dừng. Bạn có thể thử lại.','retryable':True}
     with connection() as c:c.execute("UPDATE chat_global_turns SET status='interrupted',response_json=?,finished_at=? WHERE id=? AND status='running'",(encode(response),now(),turn['id']))
     turn.update(status='interrupted',response_json=encode(response))
    finally:lock.release()
  turn['response']=decode(turn.pop('response_json'));turn.pop('request_key',None)
 return {'success':True,'id':key,'state':decode(row['state_json']),'turns':turns,'analysis_jobs':watches}

def save_turn(turn_id,response,status='complete'):
 with connection() as c:c.execute('UPDATE chat_global_turns SET status=?,response_json=?,finished_at=? WHERE id=?',(status,encode(response),now(),turn_id))

def generate(task,key,turn_id,path,lock):
 try:
  with use_database(path),audit() as usage:
   if task['deferred']=='article':
    from agent.article_chat import ask_article
    response,status=ask_article(task['body'])
    if status==202:response={'success':False,'answer':'Bài này đang được xử lý ở một cửa sổ khác. Bạn có thể thử lại.','retryable':True}
    else:
     response.setdefault('actions',[])
     if response.get('article'):response['actions'].append({'kind':'external','url':response['article']['url'],'label':'Mở bài gốc'})
    response['retry_action']={'kind':'article',**task['body']}
    response['context_label']='Bài báo · '+(response.get('article') or {}).get('title',task.get('context_label','Bài đã chọn'))
   else:
    from agent.ollama_client import get_client,OllamaConnectionError
    from agent.analysis_chat import SYSTEM
    from agent.chat_language import present
    base=present(task['base'])
    try:
     client=get_client();text=client.chat([{'role':'system','content':SYSTEM+' Chỉ diễn giải các dữ kiện kèm ngày đã cho, không sáng tạo nguyên nhân từ tin.'},{'role':'user','content':encode(task['facts'])+'\n'+task['message']}],temperature=.1,max_tokens=240,max_attempts=1)
     response={**base,'answer':base['answer']+'\nDiễn giải: '+text,'model':client.model}
    except (OllamaConnectionError,ValueError):response={**base,'answer':base['answer']+' Bạn vẫn có thể tra giá và chỉ số. Phần diễn giải AI hiện chưa sẵn sàng.','retryable':True}
   if not response.get('answer'):response['answer']=response.get('error','Chưa có kết quả; bạn có thể thử lại.')
   response['usage']={k:v+task.get('usage',{}).get(k,0) for k,v in usage.items()}
   save_turn(turn_id,response,'complete' if response.get('success') else 'failed')
 except Exception as exc:
  with use_database(path):save_turn(turn_id,{'success':False,'answer':'Mình chưa xử lý được câu hỏi này. Bạn có thể thử lại.','retryable':True,'retry_action':{'kind':'article',**task['body']} if task.get('deferred')=='article' else None,'usage':dict(usage) if 'usage' in locals() else task.get('usage',{})},'failed')
 finally:lock.release()

def submit(key,body):
 initialize()
 if not isinstance(body,dict):return {'success':False,'error':'Yêu cầu phải là JSON object'},400
 message=str(body.get('message') or '').strip()[:2000];action=body.get('action') or {};request_key=str(body.get('request_key') or uuid.uuid4().hex)[:80]
 if not isinstance(action,dict) or not isinstance(body.get('view') or {},dict):return {'success':False,'error':'Ngữ cảnh hoặc hành động không hợp lệ'},400
 if not message and not action:return {'success':False,'error':'Vui lòng nhập câu hỏi'},400
 guard=ProcessFileLock(str(get_db_path())+'.chat-conversation-'+hashlib.sha256(key.encode()).hexdigest()+'.lock')
 if not guard.acquire():return {'success':False,'error':'Hội thoại đang nhận một lượt hỏi; vui lòng thử lại.','retryable':True},409
 try:
  with connection() as c:
   conv=c.execute('SELECT * FROM chat_conversations WHERE id=?',(key,)).fetchone()
   if not conv:return {'success':False,'error':'Không tìm thấy hội thoại'},404
   old=c.execute('SELECT id FROM chat_global_turns WHERE conversation_id=? AND request_key=?',(key,request_key)).fetchone()
   if old:return {'success':True,'turn_id':old['id'],'reused':True},200
   state=decode(conv['state_json'])
  started=time.monotonic()
  with audit() as usage:response,next_state=resolve(message,state,body.get('view') or {},action)
  from agent.chat_language import present
  response=present(response)
  response['lookup_seconds']=round(time.monotonic()-started,4)
  response['usage']=dict(usage);turn_id=uuid.uuid4().hex;deferred=response.get('deferred');task_lock=None
  if deferred:
   task_lock=ProcessFileLock(str(get_db_path())+'.chat-turn-'+turn_id+'.lock')
   if not task_lock.acquire():raise RuntimeError('Task lock unavailable')
  label={'comparison':'So sánh '+' / '.join(next_state.get('symbols',[])),'portfolio':'Danh mục đầu tư','watchlist':'Danh sách theo dõi · 7 ngày','news':'Tin đã lưu · '+str(next_state.get('symbol') or 'danh mục'),'article':'Bài đã chọn · '+str(next_state.get('article_title') or '')}.get(next_state.get('topic'),((next_state.get('symbol') or '')+' · '+str((next_state.get('market_state') or {}).get('period',{}).get('n',5))+' phiên').strip(' ·'))
  response.setdefault('context_label',label)
  if (next_state.get('topic')=='stock' and next_state.get('last_intent')=='valuation') or ((response.get('evidence') or {}).get('valuation') and next_state.get('topic')=='stock'):response['context_label']=(next_state.get('symbol') or '')+' · '+('Năm' if next_state.get('valuation_mode')=='year' else 'Quý')+' · '+str(next_state.get('valuation_period') or 'kỳ mới nhất đã lưu')
  with connection() as c:
   c.execute('INSERT INTO chat_global_turns VALUES(?,?,?,?,?,?,?,?)',(turn_id,key,request_key,message or action.get('label','Bài đã chọn'),'running' if deferred else 'complete',encode({'answer':'Đang xử lý…','context_label':response['context_label'],'retry_action':{'kind':'article',**response['body']} if deferred=='article' else None}) if deferred else encode(response),now(),None if deferred else now()))
   c.execute('UPDATE chat_conversations SET state_json=? WHERE id=?',(encode(next_state),key))
  if deferred:threading.Thread(target=generate,args=(response,key,turn_id,get_db_path(),task_lock),daemon=True,name='chat-'+turn_id[:8]).start()
  return {'success':True,'turn_id':turn_id,'pending':bool(deferred),'response':None if deferred else response},202 if deferred else 200
 finally:guard.release()
