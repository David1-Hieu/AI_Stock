import os,sys,subprocess,json,tempfile,uuid,hashlib
from pathlib import Path
root=Path.cwd();out=root/'docs/verification/system-audit/repro-20261206'
for d in ['scripts','api','logs']:(out/d).mkdir(parents=True,exist_ok=True)
venv=Path(tempfile.gettempdir())/('ai-stock-clean-20261206-'+uuid.uuid4().hex[:8]);subprocess.run([sys.executable,'-m','venv',str(venv)],check=True)
info={'venv':str(venv),'python':str(venv/'Scripts/python.exe'),'base_python':sys.executable,'base_version':sys.version,'requirements_sha256':hashlib.sha256((root/'requirements.txt').read_bytes()).hexdigest(),'command':[str(venv/'Scripts/python.exe'),'-m','pip','install','--no-input','-r',str(root/'requirements.txt')],'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()};(out/'api/environment.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
print('Clean environment',venv,flush=True)
with (out/'logs/pip-install.log').open('w',encoding='utf-8') as log:r=subprocess.run(info['command'],stdout=log,stderr=subprocess.STDOUT,cwd=root)
info['pip_exit_code']=r.returncode;(out/'api/environment.json').write_text(json.dumps(info,indent=2),encoding='utf-8');print('pip exit',r.returncode,flush=True)
