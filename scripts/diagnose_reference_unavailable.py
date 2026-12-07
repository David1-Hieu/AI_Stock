import json,logging,time,traceback
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
print('started',flush=True)
from services.symbol_validation_service import validate_analysis_symbol,_symbols_for_validation
print('imported',flush=True)
from services.source_diagnostics import upstream_status
start=time.perf_counter()
try:print('symbols',sorted(_symbols_for_validation('PVD'))[:4],flush=True)
except Exception as e:print('error',json.dumps({'type':type(e).__name__,'code':getattr(e,'code',None),'upstream_status':upstream_status(e),'frames':[(f.filename,f.name,f.lineno) for f in traceback.extract_tb(e.__traceback__)]}),flush=True)
print('seconds',time.perf_counter()-start,flush=True)
print('validation',json.dumps(validate_analysis_symbol('PVD'),ensure_ascii=False),flush=True)
