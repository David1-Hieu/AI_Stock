"""Independent supported interfaces; no profile gate, no credential logging."""
import sys,json,time,logging
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env');logging.disable(logging.CRITICAL)
from vnstock import Fundamental,Market
from services.symbol_validation_service import validate_analysis_symbol
import httpx
original=httpx.Client.send;http=[]
def send(self,request,*args,**kwargs):
 response=original(self,request,*args,**kwargs)
 if request.url.host=='open-api.fhsc.com.vn':http.append({'path':request.url.path,'params':{k:v for k,v in request.url.params.items() if k in {'symbol','type','period','page'}},'status':response.status_code})
 return response
httpx.Client.send=send
out=ROOT/'docs/verification/hpg-independent';out.mkdir(parents=True,exist_ok=True)
steps=[('profile',lambda:validate_analysis_symbol('HPG')),('income-quarter',lambda:Fundamental('fhsc').equity('HPG').income_statement(period='quarter',lang='vi',format='wide')),('balance-quarter',lambda:Fundamental('fhsc').equity('HPG').balance_sheet(period='quarter',lang='vi',format='wide')),('ratio-year',lambda:Fundamental('fhsc').equity('HPG').ratio(period='year')),('price',lambda:Market('fhsc').equity('HPG').ohlcv(start='2026-09-01',end='2026-11-20'))]
results=[]
for name,call in steps:
 t=time.perf_counter();n=len(http)
 try:
  value=call()
  result={'step':name,'success':True,'mode':'direct_api'}
  if name=='profile':result.update(success=value.get('valid',False),reason=value.get('reason'))
  else:result.update(attrs=value.attrs,rows=json.loads(value.to_json(orient='records')),columns=list(value.columns))
 except Exception as exc:result={'step':name,'success':False,'mode':'direct_api','error_type':type(exc).__name__,'http_status':getattr(exc,'http_status',None)}
 result.update(seconds=round(time.perf_counter()-t,3),http=http[n:]);results.append(result)
 (out/'direct-source.json').write_text(json.dumps(results,ensure_ascii=False,indent=2,default=str),encoding='utf8')
 print(name,result['success'],result.get('http_status'),result['seconds'],flush=True)
