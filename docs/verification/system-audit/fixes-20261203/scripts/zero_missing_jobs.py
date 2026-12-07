import json,sqlite3,copy
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:5012'
with sqlite3.connect(OUT/'qa.sqlite') as c:
 c.row_factory=sqlite3.Row;original=dict(c.execute("SELECT * FROM analysis_jobs WHERE id='audit-pvd-20261120'").fetchone());raw=original['result_json'];variants=[]
 for value,tag in [(88,'competing'),(0,'zero'),(None,'missing')]:
  row=copy.deepcopy(original);row['id']='audit-pvd-'+tag;row['cache_key']='qa-'+tag;bundle=json.loads(raw);bundle['scoring']['components']['fundamental']['score']=value;bundle['scoring']['components']['fundamental']['available']=value is not None;row['result_json']=json.dumps(bundle,ensure_ascii=False);row['created_at']='2026-12-03T23:59:00+07:00';row['finished_at']=row['created_at'];keys=list(row);c.execute('INSERT INTO analysis_jobs('+','.join(keys)+') VALUES('+','.join('?' for _ in keys)+')',[row[k] for k in keys]);variants.append(row['id'])
proof={}
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900})
 for id,expected in [('audit-pvd-competing','88/100'),('audit-pvd-zero','0/100'),('audit-pvd-missing','Chưa đủ dữ liệu'),('audit-pvd-20261120','51/100')]:
  p.goto(BASE+'/analysis/PVD?job='+id);p.wait_for_function('(id)=>window.analysisChatContext?.job_id===id',arg=id);p.locator('[data-tab="overview"]').click();text=p.locator('#tab-overview').inner_text();assert expected in text,(id,text);proof[id]={'summary':text,'context':p.evaluate('window.analysisChatContext'),'strip':p.locator('#scoreStrip').inner_text()};p.reload();p.wait_for_function('(id)=>window.analysisChatContext?.job_id===id',arg=id);assert expected in p.locator('#tab-overview').inner_text()
 b.close()
with sqlite3.connect(OUT/'qa.sqlite') as c:
 assert c.execute("SELECT result_json FROM analysis_jobs WHERE id='audit-pvd-20261120'").fetchone()[0]==raw
 for id in variants:c.execute('DELETE FROM analysis_jobs WHERE id=?',(id,))
proof['original_result_json_unchanged']=True;(OUT/'api/zero-missing-job-selection.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS zero/null/competing same-session job, F5 pinned original51; original result unchanged')
