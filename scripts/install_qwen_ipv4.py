"""Optional official Ollama-registry IPv4 download; verify every blob before install."""
import hashlib,json,socket,subprocess,time,os
from pathlib import Path
import requests,urllib3.util.connection
urllib3.util.connection.allowed_gai_family=lambda:socket.AF_INET
TAG='qwen3:4b-instruct-2507-q4_K_M';REG='https://registry.ollama.ai/v2/library/qwen3'
def main():
 r=requests.get(REG+'/manifests/4b-instruct-2507-q4_K_M',timeout=20);r.raise_for_status();manifest=r.json();root=Path(os.getenv('OLLAMA_MODELS',str(Path.home()/'.ollama/models')))/'blobs';root.mkdir(parents=True,exist_ok=True)
 for layer in manifest['layers']+[manifest['config']]:
  digest=layer['digest'];expected=digest.split(':')[1];target=root/digest.replace(':','-')
  if target.exists() and hashlib.file_digest(target.open('rb'),'sha256').hexdigest()==expected:continue
  partial=target.with_suffix('.ipv4-download');start=partial.stat().st_size if partial.exists() else 0
  try:
   if layer['size']>100000000:
    from concurrent.futures import ThreadPoolExecutor
    count=16;chunk=(layer['size']+count-1)//count
    def segment(n):
     begin=n*chunk;end=min(layer['size'],begin+chunk)-1;piece=Path(str(partial)+'.segment-'+str(n));completed=piece.stat().st_size if piece.exists() else 0
     if begin+completed>end:return piece
     with requests.get(REG+'/blobs/'+digest,headers={'Range':f'bytes={begin+completed}-{end}'},stream=True,timeout=(15,45)) as response:
      response.raise_for_status()
      if response.status_code!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {begin+completed}-'):raise RuntimeError('Range not supported')
      with piece.open('ab') as f:
       remaining=end-begin+1-completed
       for block in response.iter_content(1024*1024):
        if len(block)>remaining:raise RuntimeError('Unexpected range length')
        f.write(block);remaining-=len(block)
       if remaining:raise RuntimeError('Incomplete range')
     print('Segment complete',n,flush=True);return piece
    with ThreadPoolExecutor(max_workers=count) as pool:pieces=list(pool.map(segment,range(count)))
    with partial.open('wb') as f:
     for piece in pieces:
      with piece.open('rb') as src:
       while block:=src.read(1024*1024):f.write(block)
    for piece in pieces:piece.unlink()
   else:
    response=requests.get(REG+'/blobs/'+digest,timeout=30);response.raise_for_status();partial.write_bytes(response.content)
   with partial.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
   if actual!=expected:raise RuntimeError('SHA256 mismatch')
   partial.replace(target);print('Verified blob',expected[:12],flush=True)
  except requests.RequestException as exc:print('Download failed',type(exc).__name__,'(URL omitted)',flush=True);return 1
 # Let the official CLI write/verify its manifest using the now-local verified blobs.
 result=subprocess.run(['ollama','pull',TAG],capture_output=True,text=True,encoding='utf8',errors='replace')
 print('Official ollama pull exit',result.returncode,flush=True);return result.returncode
if __name__=='__main__':raise SystemExit(main())
