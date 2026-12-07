import subprocess,json,os,time,requests
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];exe=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/ollama.exe'
pid=int(subprocess.check_output(['pwsh','-NoProfile','-Command','Get-NetTCPConnection -State Listen -LocalPort11434 | Select-Object -ExpandProperty OwningProcess -Unique'.replace('LocalPort11434','LocalPort 11434')],text=True).strip());p=json.loads(subprocess.check_output(['pwsh','-NoProfile','-Command',f'Get-CimInstance Win32_Process -Filter "ProcessId = {pid}" | Select-Object ExecutablePath,CommandLine | ConvertTo-Json'],text=True));assert Path(p['ExecutablePath'])==exe and 'serve' in p['CommandLine'];subprocess.run(['taskkill','/PID',str(pid),'/F'],check=True,capture_output=True);time.sleep(.8)
try:
 env=os.environ.copy();env['PYTHONPATH']=str(Path(os.environ['TEMP'])/'ai-stock-browser-qa')
 with (OUT/'logs/offline-chat.log').open('w',encoding='utf-8') as f:r=subprocess.run([r'C:\Users\ASUS-PRO\.venv\Scripts\python.exe',str(OUT/'scripts/offline_chat.py')],env=env,stdout=f,stderr=subprocess.STDOUT,timeout=150)
 print('OFFLINE',r.returncode);print((OUT/'logs/offline-chat.log').read_text(encoding='utf-8'))
finally:
 env=os.environ.copy();env.update(OLLAMA_MODELS=r'D:\AIStock-Ollama\models',OLLAMA_NUM_PARALLEL='1');server=subprocess.Popen([str(exe),'serve'],env=env,stdout=open('D:/AIStock-Ollama/display-fix-ollama.out.log','w'),stderr=open('D:/AIStock-Ollama/display-fix-ollama.err.log','w'),creationflags=subprocess.CREATE_NO_WINDOW)
 for _ in range(50):
  try:
   tags=requests.get('http://localhost:11434/api/tags',timeout=1).json();assert any(m['name']=='qwen3:4b-instruct-2507-q4_K_M' for m in tags['models']);break
  except (requests.RequestException,AssertionError):time.sleep(.3)
 else:raise RuntimeError('restore Qwen failed')
 (OUT/'api/ollama-final.json').write_text(json.dumps({'pid':server.pid,'models_dir':env['OLLAMA_MODELS'],'tags':tags},ensure_ascii=False,indent=2),encoding='utf-8');print('Ollama restored',server.pid)
