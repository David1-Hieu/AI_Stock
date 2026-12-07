import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
os.environ.update(STOCK_ANALYZE_DB=str(ROOT/'docs/verification/global-chat/ui-qa.sqlite'),NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='false',AI_STOCK_MANAGED_RUN='0')
from database import init_db,upsert_daily_prices,upsert_technical_snapshot
from services.analysis_jobs import initialize
from tests.test_market_chat import DATES
init_db();initialize()
rows=[]
for code,step in [('PVD',1),('HPG',.5),('VNINDEX',.6)]:
 for i,d in enumerate(DATES):rows.append(dict(symbol=code,trade_date=d,open=110,close=100+i*step,source='qa_replay:fhsc',price_unit='vnd' if code!='VNINDEX' else 'point',adjustment_basis='provider_default:fhsc',session_status='provider_closed'))
rows.extend([dict(symbol=s,trade_date='2026-12-02',close=v,source='qa_replay:fhsc',price_unit='vnd',adjustment_basis='provider_default:fhsc',session_status='provider_closed') for s,v in [('PVD',100),('HPG',102)]])
rows.append(dict(symbol='VNINDEX',trade_date='2026-12-02',close=104.2,source='qa_replay:fhsc',price_unit='point',adjustment_basis='provider_default:fhsc',session_status='provider_closed'))
upsert_daily_prices(rows);upsert_technical_snapshot(dict(symbol='PVD',trade_date='2026-11-30',rsi=0,macd=0,technical_score=0));upsert_technical_snapshot(dict(symbol='HPG',trade_date='2026-12-01',rsi=65))
from app import app
app.run(host='127.0.0.1',port=5011,use_reloader=False)
