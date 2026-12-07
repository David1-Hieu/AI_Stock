"""Baseline run.ps1 browser trace; uses isolated QA5004 SQLite and real FHSC."""
import json,time,re,sqlite3
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/"docs/verification/analysis-resume";base="http://127.0.0.1:5004";network=[];failures=[]
log=Path.home()/"AppData/Local/Temp/analysis-resume-before.err.log"
result={"mode":"real FHSC on run.ps1 QA5004 before changes","network":network,"request_failures":failures}
def save():(OUT/"before.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True);p=b.new_page(viewport={"width":1440,"height":900})
 def attach(page,case):
  page.on("request",lambda r:network.append({"case":case,"event":"request","url":r.url,"at":time.time()}) if "/api/analysis-data/" in r.url else None)
  page.on("response",lambda r:network.append({"case":case,"event":"response","url":r.url,"status":r.status,"request_id":r.headers.get("x-request-id"),"at":time.time()}) if "/api/analysis-data/" in r.url else None)
  page.on("requestfailed",lambda r:failures.append({"case":case,"url":r.url,"failure":r.failure}))
 attach(p,"backend_already_running")
 p.goto(base+"/analysis",wait_until="networkidle");p.locator("#analysisSymbolInput").fill("HPG");start=time.perf_counter();p.locator("#analysisSymbolForm button").click();p.wait_for_url("**/analysis/HPG");p.wait_for_selector("#analysisQuote .instrument-price",timeout=90000);p.wait_for_selector(".finance-loading",state="attached",timeout=20000)
 result["chart_seconds"]=time.perf_counter()-start;p.locator(".analysis-workbench-head").screenshot(path=str(OUT/"before-price.png"));p.locator('a[href="/watchlist"]').first.click();p.wait_for_url("**/watchlist");save()
 deadline=time.monotonic()+240
 while time.monotonic()<deadline:
  traces=re.findall(r"stock_request id=(\w+).*?path=/api/analysis-data/HPG status=(\d+) seconds=([\d.]+)",log.read_text(encoding="utf8"))
  if len(traces)>=2:break
  p.wait_for_timeout(500)
 result["backend_finished_while_away"]=len(traces)>=2;result["flask_requests"]=traces;result["waited_seconds"]=time.perf_counter()-start
 c=sqlite3.connect((OUT/"baseline.sqlite").as_uri()+"?mode=ro",uri=True);result["saved_scoring_rows"]=c.execute("select count(*) from scoring_snapshots where symbol='HPG'").fetchone()[0];result["tables"]= [x[0] for x in c.execute("select name from sqlite_master where type='table'")];c.close()
 p.locator('a[href="/analysis"]').first.click();p.wait_for_url("**/analysis");result["sidebar_symbol_after_return"]=p.locator("#analysisSymbolInput").input_value();p.screenshot(path=str(OUT/"before-sidebar-return.png"),full_page=True)
 # Controlled RAF delay proves the other gap: technical has rendered, full never sent.
 early=b.new_page();attach(early,"leave_before_finance_callback");early.add_init_script("window.requestAnimationFrame=cb=>setTimeout(()=>cb(performance.now()),1800)");early.goto(base+"/analysis/HPG",wait_until="domcontentloaded");early.wait_for_selector("#analysisQuote .instrument-price",timeout=90000);early.goto(base+"/watchlist",wait_until="networkidle");early.wait_for_timeout(4000)
 result["early_full_request_count"]=sum(1 for x in network if x["case"]=="leave_before_finance_callback" and x["event"]=="request" and "scope=technical" not in x["url"]);early.close();save()
 count=len(network);p.goto(base+"/analysis/HPG",wait_until="domcontentloaded");p.wait_for_selector("#analysisQuote .instrument-price",timeout=90000);p.wait_for_selector(".finance-loading",state="attached",timeout=10000);result["return_started_new_requests"]=network[count:];p.screenshot(path=str(OUT/"before-explicit-return.png"),full_page=True);save();b.close()
print(json.dumps({k:v for k,v in result.items() if k not in ['network','tables','request_failures']},ensure_ascii=False))
