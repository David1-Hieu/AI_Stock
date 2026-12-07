"""Isolated real FHSC EOD tick; no finance, sentiment or LLM request."""
import os,json,sqlite3,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
OUT=ROOT/'docs/verification/exchange-eod';OUT.mkdir(parents=True,exist_ok=True)
source=sqlite3.connect(ROOT/'data/stock_analyze.db');target=sqlite3.connect(OUT/'qa-live.sqlite');source.backup(target);source.close()
target.execute("DELETE FROM watchlist");target.execute("DELETE FROM holdings");target.execute("INSERT INTO watchlist(symbol,note,status,added_at) VALUES('HPG','','ACTIVE',datetime('now'))");target.commit();target.close()
os.environ['STOCK_ANALYZE_DB']=str(OUT/'qa-live.sqlite');os.environ['EOD_CATCHUP_DAYS']='2'
from services.exchange_eod_scheduler import ExchangeEOD,connect
m=ExchangeEOD();start=time.monotonic();m.tick()
with connect(m.path) as c:rows=[dict(r) for r in c.execute('SELECT * FROM exchange_eod_jobs')]
result={'mode':'real gateway FHSC prices, DNSE metadata, official calendar; isolated DB copied from production, only HPG subscribed','seconds':time.monotonic()-start,'jobs':rows,'universe':m.universe()}
(OUT/'live.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False))
