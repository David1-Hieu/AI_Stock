import os,sys,threading,json,time,copy,requests
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
Q=ROOT/'outputs/ui-ux-v4/_qa';os.environ.update(STOCK_ANALYZE_DB=str(Q/'frozen.sqlite'),EOD_ENABLED='true',NEWS_SCHEDULER_ENABLED='false',AI_STOCK_MANAGED_RUN='0')
# QA renders the actual Flask routes against a snapshot. No provider fetch is needed to inspect saved UI.
external=[];orig=requests.sessions.Session.request
def local_only(self,method,url,*a,**kw):
 if urlparse(str(url)).hostname not in ('127.0.0.1','localhost','::1'):
  external.append({'method':method,'host':urlparse(str(url)).hostname});raise requests.ConnectionError('QA provider access disabled; saved data inspection')
 return orig(self,method,url,*a,**kw)
requests.sessions.Session.request=local_only
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
app=create_app(start_background=False);server=make_server('127.0.0.1',5014,app,threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();BASE='http://127.0.0.1:5014';phase=sys.argv[1] if len(sys.argv)>1 else 'before';out=ROOT/'outputs/ui-ux-v4';records=[];errors=[]
import sqlite3
from contextlib import ExitStack
extra=[]
def passed(name,details):extra.append({'name':name,'details':details,'pass':True});print('PASS',name,flush=True)
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True)
  c=b.new_context(viewport={'width':1280,'height':500},color_scheme='dark',device_scale_factor=1);p=c.new_page();p.goto(BASE+'/watchlist',wait_until='domcontentloaded');p.locator('tr[data-symbol="PVD"]').wait_for();p.locator('#sidebar a[href="/settings"]').scroll_into_view_if_needed();box=p.locator('#sidebar a[href="/settings"]').bounding_box();assert box['y']>=0 and box['y']+box['height']<=500;passed('short desktop sidebar last route reachable',box);c.close()
  c=b.new_context(viewport={'width':390,'height':844},color_scheme='dark',device_scale_factor=1);p=c.new_page();p.goto(BASE+'/analysis',wait_until='domcontentloaded');p.locator('#analysisSymbolInput').wait_for();assert p.locator('.analysis-title-label').is_visible();assert p.locator('.analysis-title-label').inner_text()=='Phân tích cổ phiếu';passed('neutral analysis entry has visible title',p.locator('.analysis-title-label').inner_text());c.close()
  # Status rendering uses only signals exposed by the existing /tags status endpoint.
  for online,installed in [(False,False),(True,False),(True,True)]:
   c=b.new_context(viewport={'width':390,'height':844});p=c.new_page()
   payload={'online':online,'configured_model_installed':installed,'active_config':{'model':'QA-model','num_ctx':4096,'num_predict':512,'keep_alive':'2m'}}
   def handler(route):route.fulfill(status=200 if online else 503,json=payload)
   p.route('**/api/agent/status',handler);p.goto(BASE+'/settings',wait_until='domcontentloaded');p.wait_for_function('!document.querySelector("[data-ollama-summary]").textContent.includes("Đang kiểm tra")');txt=p.locator('.setting-item [data-ollama-summary]').inner_text();expect='Chưa kết nối' if not online else 'Có mô hình' if installed else 'Chưa có mô hình';assert expect in txt;passed('status '+str((online,installed)),txt);c.close()
  # No current endpoint proves model-resident/loading state; do not fabricate one.
  c=b.new_context(viewport={'width':1440,'height':900});p=c.new_page();conn=sqlite3.connect(Q/'frozen.sqlite');bundle=json.loads(conn.execute("select result_json from analysis_jobs where symbol='PVD' and state='complete' order by finished_at desc limit 1").fetchone()[0]);conn.close();ev=[]
  def valid(s):ev.append(('profile',s));return {'valid':True,'symbol':s,'is_bank':False}
  def tech(s,**kw):return copy.deepcopy(bundle['technical']),copy.deepcopy(bundle['chart'])
  def full(s,**kw):ev.append(('finance',s));time.sleep(3);return copy.deepcopy(bundle)
  with ExitStack() as stack:
   for target,kw in [('services.symbol_validation_service.validate_analysis_symbol',{'side_effect':valid}),('services.analysis_service.build_technical_bundle',{'side_effect':tech}),('services.analysis_service.get_analysis_bundle',{'side_effect':full})]:stack.enter_context(patch(target,**kw))
   p.goto(BASE+'/analysis/PVD?job=6102659202a041488b018a4a984c1783',wait_until='domcontentloaded');p.locator('#analysisQuote .instrument-price').wait_for()
   with p.expect_response(lambda r:urlparse(r.url).path=='/api/analysis-jobs' and r.request.method=='POST') as response:p.locator('#refreshAnalysis').click()
   job=response.value.json()['job']['id'];p.locator('#analysisSymbolInput').fill('ACB');p.locator('#analysisSymbolForm button').click();p.wait_for_url('**/analysis/ACB**',wait_until='domcontentloaded');p.locator('#analysisQuote .instrument-price').wait_for();p.wait_for_timeout(3600);assert p.locator('.analysis-symbol-title').inner_text()=='ACB';assert p.locator('#analysisSymbolInput').input_value()=='ACB';assert '20,05' in p.locator('#analysisQuote').inner_text() or p.locator('#analysisQuote .instrument-price').inner_text()!='16,95';passed('PVD refresh finishes without overwriting ACB',{'background_job':job,'shown_symbol':'ACB','price':p.locator('#analysisQuote .instrument-price').inner_text(),'replay_events':ev})
  c.close();b.close()
finally:
 from services.analysis_jobs import stop_workers
 stop_workers();server.shutdown();(Q/'extra-checks.json').write_text(json.dumps({'checks':extra,'external_attempts':external},ensure_ascii=False,indent=2),encoding='utf-8')

