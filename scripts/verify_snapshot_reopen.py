"""Verify final cache profile, point history and restart in the existing live QA DB."""
import os,sys,json,subprocess,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));OUT=ROOT/"docs/verification/snapshot-history"
r=json.loads((OUT/"live-result.json").read_text(encoding="utf8"));symbol=r["symbol"]
os.environ.update(STOCK_ANALYZE_DB=r["db"],NEWS_SCHEDULER_ENABLED="false",AI_STOCK_MANAGED_RUN="0",PYTHONIOENCODING="utf-8")
from app import create_app
import httpx
requests=[];send=httpx.Client.send

def capture(client,request,*a,**kw):
 response=send(client,request,*a,**kw)
 if request.url.host=="open-api.fhsc.com.vn":requests.append({"path":request.url.path,"status":response.status_code})
 return response
start=time.perf_counter()
with patch.object(httpx.Client,"send",capture):
 client=create_app().test_client();refresh=client.post("/api/prices/refresh",json={"symbols":[symbol]}).json
 assert refresh["success"],refresh
 first=client.get("/api/watchlist").json["data"][0]
 assert first["price_status"]["cache_hit"] and first["latest_analysis"]["final_score"] is not None
 from database import get_analysis_revisions
 history=get_analysis_revisions(symbol)
 assert any(x["kind"]=="scoring" for x in history) and any(x["kind"]=="recommendation" for x in history)
code="""import json
from unittest.mock import patch
from app import create_app
with patch('services.price_history_refresh.get_market_data_service',side_effect=AssertionError('unexpected download on restart')):
 row=create_app().test_client().get('/api/watchlist').json['data'][0]
 assert row['price_status']['success'] and row['price_status']['cache_hit']
 print('RESULT:'+json.dumps(row,ensure_ascii=False))
"""
child=subprocess.run([sys.executable,"-c",code],cwd=ROOT,env=os.environ.copy(),capture_output=True,text=True,encoding="utf8",timeout=60)
assert child.returncode==0,child.stderr
row=json.loads(next(x[7:] for x in child.stdout.splitlines() if x.startswith("RESULT:")))
for key in ["trade_date","close"]:assert row["latest_snapshot"][key]==first["latest_snapshot"][key]
for key in ["average_close_5d","return_5d","relative_strength_vnindex"]:assert row["five_day_analysis"][key]==first["five_day_analysis"][key]
result={"mode":"fresh FHSC price refresh with final cache profile, then new Python/Flask process reading persisted QA SQLite","symbol":symbol,"profile":first["price_status"]["request_profile"],"fresh_refresh_http":requests,"seconds":time.perf_counter()-start,"new_process_extra_fhsc_requests":0,"price":row["latest_snapshot"],"indicators":row["five_day_analysis"],"analysis":row["latest_analysis"],"recommendation":row["latest_recommendation"],"revision_count":len(history)}
(OUT/"restart-final.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps({"symbol":symbol,"close":row["latest_snapshot"]["close"],"date":row["latest_snapshot"]["trade_date"],"fresh_requests":len(requests),"new_process_extra_requests":0,"score":row["latest_analysis"]["final_score"],"revisions":len(history)},ensure_ascii=False))
