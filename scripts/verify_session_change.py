"""Read-only FHSC daily audit and real browser evidence for session change labels."""
import argparse,json,time,sys,logging
from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit,parse_qsl
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
VN=ZoneInfo('Asia/Ho_Chi_Minh');OUT=ROOT/'docs/verification/session-change';OUT.mkdir(parents=True,exist_ok=True)
parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['source','before','after']);args=parser.parse_args()
def save(name,obj):
 (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf8')
if args.mode=='source':
 import httpx
 from unittest.mock import patch
 from vnstock import Market
 from data.providers.vnstock_provider import _standardize
 log=[];original=httpx.Client.send
 def send(client,request,*a,**kw):
  started=time.perf_counter();response=original(client,request,*a,**kw)
  if request.url.host=='open-api.fhsc.com.vn':
   response.read();log.append({'path':request.url.path,'params':{k:v for k,v in request.url.params.items() if not any(x in k.lower() for x in ['key','token','secret'])},'status':response.status_code,'fetched_at':datetime.now(VN).isoformat(),'seconds':round(time.perf_counter()-started,3),'body':response.json()})
  return response
 result={'mode':'Fresh Market(fhsc).equity(symbol).ohlcv; no repository cache; default FHSC price basis, adjustment metadata not assumed','collected_at':datetime.now(VN).isoformat(),'symbols':{}}
 with patch.object(httpx.Client,'send',send):
  for symbol in ['ACB','FPT','PVD']:
   started=time.perf_counter();count=len(log)
   try:
    raw=Market('fhsc').equity(symbol).ohlcv(start='2026-11-26',end='2026-11-30',interval='1D',compat='v5')
    normalized=_standardize(raw,'vnstock6:fhsc');normalized['date']=normalized['date'].dt.normalize();normalized=normalized.drop_duplicates('date',keep='last')
    item={'raw_columns':list(raw.columns),'raw_rows':raw.to_dict(orient='records'),'normalized':normalized.to_dict(orient='records'),'provider':normalized.attrs.get('provider'),'price_unit':normalized.attrs.get('price_unit'),'repo_cache_used':False,'http_requests':log[count:],'seconds':round(time.perf_counter()-started,3)}
    rows={str(x['date'])[:10]:x for x in item['normalized']};a=rows.get('2026-11-27');b=rows.get('2026-11-30')
    item['comparison']={'previous_date':'2026-11-27','date':'2026-11-30','previous_close':a['close'] if a else None,'close':b['close'] if b else None,'delta':b['close']-a['close'] if a and b else None,'pct':(b['close']/a['close']-1)*100 if a and b and a['close'] else None}
   except Exception as e:item={'error_type':type(e).__name__,'upstream_status':getattr(e,'upstream_status',None),'http_requests':log[count:],'seconds':round(time.perf_counter()-started,3)}
   result['symbols'][symbol]=item;save('fhsc-source.json',result);print(json.dumps({'symbol':symbol,'comparison':item.get('comparison'),'columns':item.get('raw_columns'),'requests':[(x['path'],x['status']) for x in item.get('http_requests',[])]},ensure_ascii=False),flush=True)
else:
 from playwright.sync_api import sync_playwright
 import requests
 base='http://127.0.0.1:5000';network=[];errors=[];ui={};requests_log=[]
 runtime=requests.get(base+'/api/diagnostics/runtime',timeout=15).json();assert runtime['repo']==str(ROOT)
 result={'mode':'Real browser / run.ps1 / no API replay','phase':args.mode,'runtime':runtime,'network':network,'ui':ui,'js_errors':errors}
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900})
  page.on('pageerror',lambda e:errors.append(str(e)))
  def response(r):
   if '/api/analysis-data/' not in r.url:return
   try:body=r.json()
   except Exception:body={}
   phase='technical' if 'scope=technical' in r.url else 'full'
   record={'url':r.url,'phase':phase,'status':r.status,'at':datetime.now(VN).isoformat(),'request_id':r.headers.get('x-request-id'),'body':body};network.append(record);save(args.mode+'-browser.json',result)
  page.on('response',response)
  try:
   for symbol in ['ACB','FPT','PVD']:
    page.goto(base+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill(symbol);started=time.perf_counter();page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/'+symbol)
    observed={};deadline=time.monotonic()+240
    while time.monotonic()<deadline:
     replies=[x for x in network if '/'+symbol+'?' in x['url']]
     if any(x['phase']=='technical' and x['status']==200 for x in replies) and 'technical' not in observed:
      observed['technical']={'quote':page.locator('#analysisQuote').inner_text(),'captured_at':datetime.now(VN).isoformat()};page.locator('.analysis-workbench-head').screenshot(path=str(OUT/f'{args.mode}-{symbol}-quote-technical.png'))
     if any(x['phase']=='full' for x in replies) or any(x['phase']=='technical' and x['status'] not in [200,502,504] for x in replies):break
     page.wait_for_timeout(150)
    page.wait_for_timeout(400);observed['final']={'quote':page.locator('#analysisQuote').inner_text(),'status':page.locator('#analysisStatus').inner_text(),'seconds':round(time.perf_counter()-started,3)}
    page.locator('.analysis-workbench-head').screenshot(path=str(OUT/f'{args.mode}-{symbol}-quote-final.png'));page.screenshot(path=str(OUT/f'{args.mode}-{symbol}-full.png'),full_page=True)
    ui[symbol]=observed;save(args.mode+'-browser.json',result);print(json.dumps({'symbol':symbol,'ui':observed},ensure_ascii=False),flush=True)
  finally:save(args.mode+'-browser.json',result);browser.close()
