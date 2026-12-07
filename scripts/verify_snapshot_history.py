"""QA-only live OHLCV / browser / restart verification; never writes the user's DB."""
import argparse,json,os,sys,time,threading,subprocess,uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/"docs/verification/snapshot-history";OUT.mkdir(parents=True,exist_ok=True)
parser=argparse.ArgumentParser();parser.add_argument("--finance",action="store_true");parser.add_argument("--symbol",default="SSI");args=parser.parse_args();SYMBOL=args.symbol.upper()
db=OUT/("qa-live-"+uuid.uuid4().hex[:8]+".sqlite")
os.environ.update(STOCK_ANALYZE_DB=str(db),NEWS_SCHEDULER_ENABLED="false",AI_STOCK_MANAGED_RUN="0",PYTHONIOENCODING="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT/".env")
import httpx,requests
from unittest.mock import patch
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
VN=ZoneInfo("Asia/Ho_Chi_Minh");source=[];network=[];errors=[];report={"symbol":SYMBOL,"mode":"live FHSC / QA SQLite / no price replay","db":str(db),"source_http":source,"network":network,"js_errors":errors,"started_at":datetime.now(VN).isoformat()}
def save():
 (OUT/"live-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding="utf8")
original=httpx.Client.send

def send(client,request,*a,**kw):
 started=time.perf_counter();response=original(client,request,*a,**kw)
 if request.url.host=="open-api.fhsc.com.vn":
  response.read();entry={"path":request.url.path,"status":response.status_code,"at":datetime.now(VN).isoformat(),"seconds":time.perf_counter()-started}
  if request.url.path.endswith("/history"):entry["body"]=response.json()
  source.append(entry);save()
 return response

server=make_server("127.0.0.1",0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{server.server_port}";report["url"]=base
try:
 with patch.object(httpx.Client,"send",send),sync_playwright() as pw:
  browser=pw.chromium.launch(channel="msedge",headless=True);page=browser.new_page(viewport={"width":1440,"height":900});page.on("pageerror",lambda e:errors.append(str(e)))
  def response(r):
   if "/api/" not in r.url:return
   if any(k in r.url for k in ["/watchlist","/analysis-data/","/prices/refresh","/analysis-history"]):
    try:body=r.json()
    except Exception:body={}
    network.append({"url":r.url,"status":r.status,"at":datetime.now(VN).isoformat(),"body":body});save()
  page.on("response",response)
  page.goto(base+"/watchlist",wait_until="networkidle");assert "Chưa có cổ phiếu theo dõi" in page.locator("#watchBody").inner_text()
  count=len(source);start=time.perf_counter();page.locator("#watchSymbol").fill(SYMBOL);page.locator("#watchAddForm button").click();page.wait_for_selector("#watchBody .ticker-link",timeout=120000);page.wait_for_timeout(400)
  data=requests.get(base+"/api/watchlist",timeout=120).json()["data"][0];report["first_add"]={"seconds":time.perf_counter()-start,"fhsc_requests":len(source)-count,"data":data,"ui":page.locator("#watchBody").inner_text()}
  raw=next(x["body"]["data"] for x in source if x["path"].endswith("/stocks/"+SYMBOL+"/history") and x["status"]==200)
  today=datetime.now(VN).date();bars={datetime.fromtimestamp(x["t"],VN).date():x for x in raw["series"] if datetime.fromtimestamp(x["t"],VN).date()<today and datetime.fromtimestamp(x["t"],VN).weekday()<5};last=[bars[x] for x in sorted(bars)][-6:]
  expected={"dates":[datetime.fromtimestamp(x["t"],VN).date().isoformat() for x in last],"closes_vnd":[x["c"] for x in last],"average_vnd":sum(x["c"] for x in last[-5:])/5,"return_pct":(last[-1]["c"]/last[0]["c"]-1)*100}
  assert data["latest_snapshot"]["trade_date"]==expected["dates"][-1];assert abs(data["latest_snapshot"]["close"]*1000-last[-1]["c"])<1e-7
  assert abs(data["five_day_analysis"]["average_close_5d"]*1000-expected["average_vnd"])<1e-7;assert abs(data["five_day_analysis"]["return_5d"]-expected["return_pct"])<1e-7
  idx=next(x["body"]["data"] for x in source if x["path"].endswith("/indices/VNINDEX/history") and x["status"]==200);idxmap={datetime.fromtimestamp(x["t"],VN).date().isoformat():x["c"] for x in idx["series"]}
  expected["vnindex_return_pct"]=(idxmap[expected["dates"][-1]]/idxmap[expected["dates"][0]]-1)*100;expected["rs_points"]=expected["return_pct"]-expected["vnindex_return_pct"]
  assert abs(data["five_day_analysis"]["relative_strength_vnindex"]-expected["rs_points"])<1e-7;report["independent_raw_comparison"]=expected
  assert data["latest_analysis"] is None and data["latest_recommendation"] is None
  page.screenshot(path=str(OUT/"watchlist-live-desktop.png"),full_page=True);page.set_viewport_size({"width":390,"height":844});page.wait_for_timeout(250);assert page.evaluate("document.documentElement.scrollWidth<=innerWidth");page.screenshot(path=str(OUT/"watchlist-live-mobile.png"),full_page=True);page.set_viewport_size({"width":1440,"height":900})
  from database import get_daily_prices
  original_count=len(get_daily_prices(SYMBOL,100));updates=[]
  for i in range(2):
   count=len(source);start=time.perf_counter();payload=requests.post(base+"/api/prices/refresh",json={"symbols":[SYMBOL]},timeout=120).json();updates.append({"seconds":time.perf_counter()-start,"fhsc_requests":len(source)-count,"success":payload["success"]});assert len(get_daily_prices(SYMBOL,100))==original_count
  report["repeat_updates"]=updates;report["price_rows"]=original_count;report["no_duplicate_price_dates"]=True;save()
  if args.finance:
   count=len(source);start=time.perf_counter();page.goto(base+"/analysis",wait_until="networkidle");page.locator("#analysisSymbolInput").fill(SYMBOL);page.locator("#analysisSymbolForm button").click();page.wait_for_url("**/analysis/"+SYMBOL);deadline=time.monotonic()+240
   while time.monotonic()<deadline:
    replies=[x for x in network if "/api/analysis-data/"+SYMBOL+"?" in x["url"] and "scope=technical" not in x["url"]]
    if replies:break
    if any(x["status"]!=200 for x in network if "/api/analysis-data/"+SYMBOL+"?" in x["url"]):break
    page.wait_for_timeout(200)
   page.wait_for_timeout(400);replies=[x for x in network if "/api/analysis-data/"+SYMBOL+"?" in x["url"] and "scope=technical" not in x["url"]]
   report["finance"]={"seconds":time.perf_counter()-start,"fhsc_requests":len(source)-count,"status":replies[-1]["status"] if replies else None,"persistence":replies[-1]["body"].get("snapshot_persistence") if replies else None,"status_ui":page.locator("#analysisStatus").inner_text()}
   page.locator('[data-tab="monitor"]').click();page.screenshot(path=str(OUT/"analysis-monitor-live.png"),full_page=True)
   if replies and replies[-1]["body"].get("snapshot_persistence",{}).get("saved"):
    assert requests.get(base+"/api/monitor/"+SYMBOL+"/analysis-history",timeout=20).json()["data"]
    page.goto(base+"/watchlist",wait_until="networkidle");page.screenshot(path=str(OUT/"watchlist-after-analysis-live.png"),full_page=True)
  assert not errors,errors;browser.close();save()
finally:server.shutdown()
# A fresh Python/Flask process must read persisted prices without another download.
code="""import json
from unittest.mock import patch
from app import create_app
with patch('services.price_history_refresh.get_market_data_service',side_effect=AssertionError('unexpected refetch after restart')):
 b=create_app().test_client().get('/api/watchlist').json['data'][0]
 assert b['price_status']['success'] and b['price_status']['cache_hit']
 print('RESULT:'+json.dumps({'date':b['latest_snapshot']['trade_date'],'close':b['latest_snapshot']['close'],'average':b['five_day_analysis']['average_close_5d'],'return':b['five_day_analysis']['return_5d'],'cache_hit':True}))
"""
child=subprocess.run([sys.executable,"-c",code],cwd=ROOT,env=os.environ.copy(),capture_output=True,text=True,encoding="utf8",timeout=60)
assert child.returncode==0,child.stderr
report["new_process_restart"]=json.loads(next(x[7:] for x in child.stdout.splitlines() if x.startswith("RESULT:")));save()
print(json.dumps({k:report[k] for k in ["db","independent_raw_comparison","repeat_updates","new_process_restart"]},ensure_ascii=False));print('first_add',report['first_add']['seconds'],report['first_add']['fhsc_requests']);print('finance',report.get('finance'))
