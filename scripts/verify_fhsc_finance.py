"""Live financial endpoint audit; only whitelisted HTTP metadata is recorded."""
import sys,os,json,time,logging
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
logging.basicConfig(level=logging.ERROR)
import httpx
from flask import g,has_request_context
from services.fundamental_data_service import VnstockDataFundamentalService
from app import create_app
import fundamental
OUT=ROOT/'docs/verification';OUT.mkdir(exist_ok=True,parents=True)
original_send=httpx.Client.send
original_load=VnstockDataFundamentalService.load_table
http=[];gateway=[];frames={}
waits=[]
from vnstock_oapi.core.transport import _RateLimiter
original_wait=_RateLimiter.wait
def measured_wait(self):
    t=time.perf_counter();result=original_wait(self);waits.append(round(time.perf_counter()-t,6));return result
_RateLimiter.wait=measured_wait
def send(self,request,*args,**kwargs):
    started=time.perf_counter()
    response=original_send(self,request,*args,**kwargs)
    if request.url.host=='open-api.fhsc.com.vn':
        fields={k:v for k,v in request.url.params.items() if k in {'symbol','type','period','page','cursor'}}
        identity=request.url.path+json.dumps(fields,sort_keys=True)
        attempt=1+sum(x['identity']==identity for x in http)
        record={'path':request.url.path,'params':fields,'identity':identity,'attempt':attempt,'seconds':round(time.perf_counter()-started,3),'status':response.status_code}
        http.append(record)
        print(json.dumps(record),flush=True)
    return response

def load(self,symbol,table,period,lang='vi'):
    started=time.perf_counter()
    key=(os.getenv('FUNDAMENTAL_DATA_SOURCE','').strip().lower(),symbol.upper(),table,period,lang)
    hit=has_request_context() and key in getattr(g,'financial_tables',{})
    n=len(http)
    wait_start=len(waits)
    frame=original_load(self,symbol,table,period,lang)
    gateway.append({'symbol':symbol,'table':table,'period':period,'cache_hit':bool(hit),'http_requests':len(http)-n,'seconds':round(time.perf_counter()-started,3),'shape':list(frame.shape),'rate_wait_seconds':round(sum(waits[wait_start:]),3)})
    frames[table+':'+period]=frame
    return frame
httpx.Client.send=send
VnstockDataFundamentalService.load_table=load
client=create_app().test_client()
for run_index,symbol in enumerate(sys.argv[1:] or ['ACB','HPG']):
    from services.symbol_validation_service import validate_analysis_symbol
    validation=validate_analysis_symbol(symbol)
    assert validation['valid'],validation.get('reason')
    http.clear();gateway.clear();frames.clear();waits.clear()
    warm = os.getenv('FINANCE_AUDIT_KEEP_CACHE')=='1' and run_index>0
    if not warm:fundamental._FINANCE_TABLE_CACHE.clear()
    started=time.perf_counter()
    response=client.get('/api/analysis-data/'+symbol+'?chart_days=90')
    payload=response.get_json()
    report={'symbol':symbol,'endpoint':'/api/analysis-data/'+symbol+'?chart_days=90','status':response.status_code,'seconds':round(time.perf_counter()-started,3),'http_count':len(http),'rate_wait_seconds':round(sum(waits),3),'http_seconds':round(sum(x['seconds'] for x in http),3),'conditions':{'symbol_prevalidated':True,'finance_cache':'warm' if warm else 'cold'},'http':list(http),'gateway':list(gateway),'payload':payload}
    ratios={}
    report['statement_schema']={k:{'columns':[str(c) for c in frame.columns[:8]],'rows':json.loads(frame.head(3).to_json(orient='records'))} for k,frame in frames.items() if not k.startswith('ratio:')}
    for key,frame in frames.items():
        if key.startswith('ratio:') and not frame.empty:
            sort=[c for c in ['year','quarter'] if c in frame]
            latest=frame.sort_values(sort,ascending=False).head(1) if sort else frame.head(1)
            ratios[key]=json.loads(latest.to_json(orient='records'))
    report['raw_latest_ratios']=ratios
    (OUT/(os.getenv('FINANCE_AUDIT_PREFIX','fhsc-finance-')+symbol+('-warm' if warm else '')+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print('RESULT',json.dumps({k:report[k] for k in ['symbol','status','seconds','http_count','gateway','raw_latest_ratios']}),flush=True)
