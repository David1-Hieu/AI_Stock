"""Controlled UI replay of captured OHLCV / successful HPG analysis on an isolated DB."""
import copy,json,os,sys,tempfile,threading,sqlite3,time
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));OUT=ROOT/"docs/verification/snapshot-history"
live=json.loads((OUT/"live-result.json").read_text(encoding="utf8"));ssi=json.loads((OUT/"initial-SSI-live.json").read_text(encoding="utf8"))
frames={}
for result,symbols in [(ssi,["SSI"]),(live,["HPG","VNINDEX","VN30"])]:
 conn=sqlite3.connect(Path(result["db"]).as_uri()+"?mode=ro",uri=True)
 for symbol in symbols:
  df=pd.read_sql_query("SELECT * FROM daily_prices WHERE symbol=? ORDER BY trade_date",conn,params=[symbol]);df=df.rename(columns={"trade_date":"date"});df.attrs.update(provider="vnstock6:fhsc",price_unit="point" if symbol in {"VNINDEX","VN30"} else "thousand_vnd");frames[symbol]=df
 conn.close()
bundle=next(x["body"] for x in live["network"] if "/api/analysis-data/HPG?" in x["url"] and "scope=technical" not in x["url"])
assert not bundle["errors"] and bundle["snapshot_persistence"]["saved"]
class Replay:
 def __init__(self):self.fail=set();self.calls=[]
 def get_ohlcv(self,symbol,days=12,interval="1D"):
  self.calls.append(symbol)
  if symbol in self.fail or symbol=="BAD":raise TimeoutError("QA unavailable")
  df=frames.get(symbol,frames["SSI"]).copy()
  if symbol=="NEW":df=df.tail(4).copy()
  return df.tail(days).copy()
replay=Replay();errors=[];results={"mode":"Replay of captured real OHLCV and HPG full JSON, with controlled source failures and short-history symbol NEW; no fresh FHSC","cases":{}};network=[]
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"STOCK_ANALYZE_DB":str(Path(tmp)/"qa.sqlite"),"NEWS_SCHEDULER_ENABLED":"false","AI_STOCK_MANAGED_RUN":"0"}),patch("services.price_history_refresh.get_market_data_service",return_value=replay):
 from app import create_app
 from database import add_watchlist,upsert_holding
 from werkzeug.serving import make_server
 from playwright.sync_api import sync_playwright
 add_watchlist("SSI")
 server=make_server("127.0.0.1",0,create_app(),threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{server.server_port}"
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel="msedge",headless=True);page=browser.new_page(viewport={"width":1440,"height":900});page.on("pageerror",lambda e:errors.append(str(e)));page.on("response",lambda r:network.append({"url":r.url,"status":r.status}) if "/api/" in r.url else None)
   def visit(path):
    response=page.goto(base+path,wait_until="networkidle");assert response.status==200,(path,response.status);page.wait_for_timeout(250)
   visit("/watchlist");assert "Giá phiên 30/11/2026" in page.locator("#watchBody").inner_text();assert "19,19" in page.locator("#watchBody").inner_text();results["cases"]["first_open_existing_code_without_prices"]=page.locator("#watchBody").inner_text()
   for symbol in ["NEW","BAD"]:
    page.locator("#watchSymbol").fill(symbol);page.locator("#watchAddForm button").click();page.wait_for_timeout(700);page.wait_for_selector('#watchBody .ticker-link[href="/analysis/'+symbol+'"]')
   text=page.locator("#watchBody").inner_text();assert "hiện có 4" in text and "Chưa có giá đóng cửa" in text;results["cases"]["missing_and_one_code_error"]=text;page.screenshot(path=str(OUT/"qa-missing-source-desktop.png"),full_page=True)
   replay.fail.add("SSI");row=page.locator('#watchBody tr').filter(has=page.locator('a.ticker-link[href="/analysis/SSI"]'));row.locator('[data-refresh]').click();page.wait_for_timeout(650);assert "19,19" in page.locator("#watchBody").inner_text();assert "Chưa cập nhật được" in page.locator("#watchBody").inner_text();results["cases"]["stale_price_after_source_failure"]=page.locator("#watchBody").inner_text()
   replay.fail.clear();row=page.locator('#watchBody tr').filter(has=page.locator('a.ticker-link[href="/analysis/SSI"]'));row.locator('[data-refresh]').click();page.wait_for_timeout(650)
   with patch("services.analysis_service.get_analysis_bundle",side_effect=lambda *a,**kw:copy.deepcopy(bundle)),patch("services.analysis_service.build_technical_bundle",return_value=(bundle["technical"],bundle["chart"])),patch("services.symbol_validation_service.validate_analysis_symbol",return_value={"valid":True,"symbol":"HPG","is_bank":False}):
    visit("/analysis/HPG");page.wait_for_selector('.finance-status',state='attached');page.locator('[data-tab="monitor"]').click();assert "20,00" in page.locator("#tab-monitor").inner_text();page.locator("#loadAnalysisHistory").click();page.wait_for_selector("#analysisHistory td");results["cases"]["monitor_history"]=page.locator("#tab-monitor").inner_text();page.screenshot(path=str(OUT/"qa-monitor-history.png"),full_page=True)
   upsert_holding("HPG",100,20)
   for path,name in [("/","dashboard"),("/portfolio","portfolio"),("/ai-reports","reports")]:
    visit(path);results["cases"][name]=page.locator('main').inner_text()[:5000];page.screenshot(path=str(OUT/f"qa-{name}.png"),full_page=True)
   assert "Giá phiên" in results["cases"]["portfolio"]
   page.set_viewport_size({"width":390,"height":844});visit("/watchlist");assert page.evaluate("document.documentElement.scrollWidth<=innerWidth");page.screenshot(path=str(OUT/"qa-missing-source-mobile.png"),full_page=True)
   assert not errors,errors;browser.close()
 finally:server.shutdown()
results.update(network=network,js_errors=errors,provider_calls=replay.calls);(OUT/"qa-ui.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8");print('PASS first open, missing history, failed code, preserved price, retry, monitor history, dashboard/portfolio/reports, mobile; all replay')
