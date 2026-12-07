import json,re,hashlib,collections
from pathlib import Path
q=Path('outputs/ui-ux-v5/_qa');before=q/'source-before';changed=[];checks=[]
for p in before.rglob('*'):
 if not p.is_file():continue
 rel=p.relative_to(before);now=Path(rel)
 if not now.exists():continue
 a=p.read_text(encoding='utf-8-sig');b=now.read_text(encoding='utf-8-sig')
 if a==b:continue
 changed.append(str(rel).replace('\\','/'))
 if now.suffix=='.html':
  for label,pattern in [('jinja',r'{{[\s\S]*?}}|{%[\s\S]*?%}'),('ids/contracts',r'\b(?:id|name|value|data-[\w-]+|action)\s*=\s*(?:"[^"]*"|\x27[^\x27]*\x27)')]:
   aa=collections.Counter(re.findall(pattern,a));bb=collections.Counter(re.findall(pattern,b));checks.append({'file':str(rel),'check':label,'preserved':not bool(aa-bb),'removed':list((aa-bb).elements())})
 if now.suffix=='.js':
  for label,pattern in [('network count',r'\b(?:fetch|setInterval|requestAnimationFrame)\s*\('),('API paths',r'/api/[\w/?.=-]+')]:
   aa=collections.Counter(re.findall(pattern,a));bb=collections.Counter(re.findall(pattern,b));checks.append({'file':str(rel),'check':label,'preserved':aa==bb,'delta':dict(bb-aa)})
  if now.name=='analysis_page.js':
   pat=r'function renderMiniChart[\s\S]*?(?=\n  (?:async )?function |\Z)';aa=re.search(pat,a);bb=re.search(pat,b);checks.append({'file':str(rel),'check':'renderMiniChart unchanged','preserved':bool(aa and bb and aa[0]==bb[0])})
hashes=json.loads((q/'hashes-before.json').read_text());print(type(hashes).__name__)
backend=[]
if isinstance(hashes,dict):
 for name,h in hashes.items():
  if isinstance(h,dict):continue
  if name.replace('\\','/').startswith(('static/','templates/','tests/')):continue
  p=Path(name)
  if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()!=h:backend.append(name)
r={'changed_vs_start':changed,'contracts':checks,'other_source_hash_changes':backend};(q/'source-guard.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'files':changed,'failed':[c for c in checks if not c['preserved']],'backend_changes':backend},ensure_ascii=False,indent=2))
