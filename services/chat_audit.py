"""Per-turn outbound HTTP counters via ContextVar; scheduler traffic is excluded."""
from contextvars import ContextVar
from contextlib import contextmanager
from urllib.parse import urlsplit
import threading
_ACTIVE=ContextVar('chat_http_usage',default=None);_installed=False;_guard=threading.Lock()
def count(url):
 usage=_ACTIVE.get()
 if usage is None:return
 p=urlsplit(str(url));host=p.hostname or ''
 if host.endswith('fhsc.com.vn'):usage['fhsc_http']+=1
 elif host in ('localhost','127.0.0.1','::1') and p.port==11434:
  usage['ollama_http']+=1
  if p.path in ('/api/chat','/api/generate'):usage['ollama_generation']+=1
 else:usage['other_http']+=1

def install():
 global _installed
 with _guard:
  if _installed:return
  import requests
  original=requests.Session.send
  def send(self,request,*args,**kwargs):count(request.url);return original(self,request,*args,**kwargs)
  requests.Session.send=send
  try:
   import httpx
   sync=httpx.Client.send;asynchronous=httpx.AsyncClient.send
   def sync_send(self,request,*args,**kwargs):count(request.url);return sync(self,request,*args,**kwargs)
   async def async_send(self,request,*args,**kwargs):count(request.url);return await asynchronous(self,request,*args,**kwargs)
   httpx.Client.send=sync_send;httpx.AsyncClient.send=async_send
  except ImportError:pass
  _installed=True
@contextmanager
def audit():
 install();usage={'fhsc_http':0,'ollama_http':0,'ollama_generation':0,'other_http':0};token=_ACTIVE.set(usage)
 try:yield usage
 finally:_ACTIVE.reset(token)
