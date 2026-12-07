"""Live-only check: no fixtures, no credentials printed."""
import sys,json,platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
import os
os.environ['MARKET_DATA_SOURCE']='fhsc'
from services.market_data_service import MarketDataService
import vnstock
print('Python',platform.python_version(),'Vnstock',vnstock.__version__)
failed=False
for symbol in ['HPG','ACB','MBB']:
    try:
        f=MarketDataService().get_ohlcv(symbol,days=90)
        assert not f.empty and f.date.is_monotonic_increasing and not f.date.duplicated().any()
        print(json.dumps({'symbol':symbol,'provider':f.attrs.get('provider'),'rows':len(f),'price_unit':f.attrs.get('price_unit'),'first':str(f.iloc[0].date),'last':str(f.iloc[-1].date),'close':float(f.iloc[-1].close),'volume':float(f.iloc[-1].volume)}))
    except Exception as exc:
        failed=True
        print(json.dumps({'symbol':symbol,'error':getattr(exc,'code','verification_failed'),'message':str(exc) if getattr(exc,'code',None) else type(exc).__name__}))
sys.exit(1 if failed else 0)
