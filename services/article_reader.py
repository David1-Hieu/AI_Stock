"""On-demand reading of configured publishers; RSS collection stays metadata-only."""
import hashlib,ipaddress,json,re,socket,time
from urllib.parse import urlsplit,urljoin
from html.parser import HTMLParser
import requests
from database import news as db
from services.analysis_jobs import connection,encode,decode,now
from services.rss_news_provider import source_config

class ReaderError(ValueError):pass
class Tree(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.root={'tag':'root','attrs':{},'kids':[]};self.stack=[self.root]
 def handle_starttag(self,tag,attrs):
  node={'tag':tag,'attrs':dict(attrs),'kids':[]};self.stack[-1]['kids'].append(node)
  if tag not in ('br','hr','img','meta','link','input','source','wbr','area','embed'):self.stack.append(node)
 def handle_endtag(self,tag):
  for i in range(len(self.stack)-1,0,-1):
   if self.stack[i]['tag']==tag:self.stack=self.stack[:i];break
 def handle_data(self,data):self.stack[-1]['kids'].append(data)

def text(node):
 if isinstance(node,str):return node
 if node['tag'] in ('script','style','nav','header','footer','aside','form','noscript','button','iframe'):return ''
 attrs=node['attrs'];classes=(attrs.get('class','')+' '+attrs.get('id','')).lower()
 if any(k in classes for k in ('related','advert','banner','social','comment','recommend','tin-lien-quan','box-ads')):return ''
 return ('\n' if node['tag'] in ('p','div','h2','h3','tr','li') else '')+' '.join(text(c) for c in node['kids'])

def extract(content):
 tree=Tree();tree.feed(content);candidates=[]
 def walk(node):
  if isinstance(node,str):return
  attrs=node['attrs'];classes=attrs.get('class','')+' '+attrs.get('id','')
  if any(s in classes for s in ('fck_detail','detail-content','detail__content','content-detail','article__body','article-content','knc-content','contentdetail','article-editor')):candidates.append(node)
  for child in node['kids']:walk(child)
 walk(tree.root)
 if not candidates:return ''
 result=max((text(n) for n in candidates),key=len)
 return '\n'.join(re.sub(r'\s+',' ',p).strip() for p in result.splitlines() if p.strip())

def publisher(article):
 source=next((s for s in source_config() if s['enabled'] and s['label']==article['source']),None)
 if not source:raise ReaderError('Nguồn bài chưa được cấu hình hoặc đã tắt')
 return urlsplit(source['published_page']).hostname.removeprefix('www.')

def validate_url(url,host):
 p=urlsplit(url)
 if p.scheme not in ('http','https') or p.username or p.password or p.port not in (None,80,443):raise ReaderError('URL bài không hợp lệ')
 if (p.hostname or '').removeprefix('www.')!=host:raise ReaderError('Chuyển hướng ngoài nguồn báo được phép')
 try:addresses=socket.getaddrinfo(p.hostname,p.port or (443 if p.scheme=='https' else 80),type=socket.SOCK_STREAM)
 except OSError:raise ReaderError('Chưa phân giải được máy chủ nguồn báo')
 if not addresses or any(not ipaddress.ip_address(x[4][0]).is_global for x in addresses):raise ReaderError('Địa chỉ nguồn không phải trang báo công khai')
 return url

def download(article):
 host=publisher(article);url=article['url'];session=requests.Session();session.trust_env=False;started=time.monotonic()
 try:
  for _ in range(4):
   validate_url(url,host)
   with session.get(url,timeout=(4,8),stream=True,allow_redirects=False,headers={'User-Agent':'AIStock-LocalReader/1.0'}) as response:
    if response.status_code in (301,302,303,307,308):url=urljoin(url,response.headers.get('Location',''));continue
    if response.status_code in (401,403):raise ReaderError('Trang yêu cầu đăng nhập hoặc từ chối truy cập công khai')
    response.raise_for_status()
    if 'html' not in response.headers.get('Content-Type','').lower():raise ReaderError('Nguồn không trả trang HTML')
    chunks=[];size=0
    for part in response.iter_content(32768):
     size+=len(part)
     if size>2*1024*1024 or time.monotonic()-started>20:raise ReaderError('Bài vượt giới hạn dung lượng hoặc thời gian tải')
     chunks.append(part)
    body=extract(b''.join(chunks).decode('utf-8',errors='replace'))
    if len(body)<250:raise ReaderError('Chưa trích được thân bài công khai; có thể cần đăng nhập hoặc cấu trúc trang chưa hỗ trợ')
    return body
  raise ReaderError('Quá nhiều chuyển hướng')
 finally:session.close()

def init(c):
 c.executescript("""CREATE TABLE IF NOT EXISTS article_documents(article_id INTEGER PRIMARY KEY,rss_hash TEXT,content_hash TEXT,level TEXT,text TEXT,read_at REAL,read_error TEXT);
 CREATE TABLE IF NOT EXISTS article_ai_cache(article_id INTEGER,content_hash TEXT,level TEXT,model TEXT,prompt_version TEXT,answer TEXT,created_at TEXT,PRIMARY KEY(article_id,content_hash,model,prompt_version));
 CREATE TABLE IF NOT EXISTS article_ai_turns(id INTEGER PRIMARY KEY,article_id INTEGER,content_hash TEXT,role TEXT,content TEXT,created_at TEXT);
 """)

def read_article(article_id,refresh=False):
 article=db.article(article_id)
 if not article:raise ReaderError('Không tìm thấy bài trong kho RSS')
 sig=hashlib.sha256(encode([article['title'],article['summary'],article['content'],article['url'],article['source'],article['published_at']]).encode()).hexdigest()
 with connection() as c:
  init(c);row=c.execute('SELECT * FROM article_documents WHERE article_id=?',(article_id,)).fetchone()
 if row and row['rss_hash']==sig and not refresh and (row['level']=='body' or time.time()-row['read_at']<30):return article,dict(row),0
 start=time.monotonic();error=None
 if article.get('content') and len(article['content'])>250:body=article['content'];level='body'
 else:
  try:body=download(article);level='body'
  except (ReaderError,requests.RequestException,OSError) as exc:
   error=str(exc) if isinstance(exc,ReaderError) else 'Chưa kết nối được trang báo'
   if row and row['rss_hash']==sig and row['level']=='body':return article,dict(row),time.monotonic()-start
   body=article.get('summary') or article['title'];level='description' if article.get('summary') else 'title'
 digest=hashlib.sha256(encode([article['title'],body,level,article['source'],article['published_at'],article['url']]).encode()).hexdigest();doc={'article_id':article_id,'rss_hash':sig,'content_hash':digest,'level':level,'text':body,'read_at':time.time(),'read_error':error}
 with connection() as c:c.execute('INSERT OR REPLACE INTO article_documents VALUES(?,?,?,?,?,?,?)',tuple(doc[k] for k in ('article_id','rss_hash','content_hash','level','text','read_at','read_error')))
 return article,doc,round(time.monotonic()-start,3)

def passages(body,question,budget=3800,cover_ends=False):
 # Select relevant paragraphs anywhere in the article, including the final paragraphs.
 parts=[p for p in body.splitlines() if p.strip()];parts=[p[i:i+900] for p in parts for i in range(0,len(p),900)]
 if len(body)<=budget:return body,False
 words=set(re.findall(r'\w+',question.lower()));rank=sorted(range(len(parts)),key=lambda i:sum(w in parts[i].lower() for w in words),reverse=True)
 selected={0,len(parts)-1} if cover_ends else set();size=sum(len(parts[i]) for i in selected)
 for i in rank:
  if i not in selected and size+len(parts[i])<=budget:selected.add(i);size+=len(parts[i])
 return '\n'.join(parts[i] for i in sorted(selected)),True
