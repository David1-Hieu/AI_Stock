"""Saved-only stock read model for global chat. Does not start source/analysis work."""
import copy,hashlib
from services.analysis_jobs import connection,decode,encode
from database import get_daily_prices_as_of,get_technical_snapshots_as_of,get_scoring_snapshot_as_of
from services.session_history import closed_rows,number,price_window,coherent,vn_now
from services.session_price_change import session_price_change
import pandas as pd

LABELS={'ACCUMULATE_ON_PULLBACK':'Tích lũy khi điều chỉnh','HOLD_OR_WATCH':'Nắm giữ / theo dõi','WATCH':'Theo dõi','CAUTION':'Thận trọng','REDUCE_OR_EXIT_REVIEW':'Xem xét giảm / thoát vị thế','WAIT_FOR_DATA':'Chờ dữ liệu','WAITING':'Chờ dữ liệu'}
def action_label(value):return LABELS.get(value,value or 'Chưa ghi nhận')

def jobs_for(symbol,as_of=None):
 with connection() as c:
  if not c.execute("SELECT 1 FROM sqlite_master WHERE name='analysis_jobs'").fetchone():return []
  rows=c.execute('SELECT * FROM analysis_jobs WHERE symbol=? ORDER BY created_at DESC,rowid DESC LIMIT 80',(symbol,)).fetchall()
 result=[]
 for raw in rows:
  r=dict(raw);b=decode(r['result_json']) or decode(r['technical_json']) or {};t=b.get('technical') or {}
  if as_of and (t.get('last_date') or '9999')>as_of and not (not t.get('last_date') and r['state'] in ('queued','running') and as_of==vn_now().date().isoformat()):continue
  r['bundle']=b;result.append(r)
 return result

def saved_context(identity):
 if not identity:return None
 with connection() as c:
  if not c.execute("SELECT 1 FROM sqlite_master WHERE name='analysis_chat_contexts'").fetchone():return None
  row=c.execute('SELECT payload_json FROM analysis_chat_contexts WHERE id=?',(identity,)).fetchone()
 return decode(row['payload_json']) if row else None

def local_prices(symbol,as_of=None):return closed_rows(get_daily_prices_as_of(symbol,end_date=as_of,limit=520))

def load_stock(symbol,as_of=None):
 as_of=as_of or vn_now().date().isoformat()
 jobs=jobs_for(symbol,as_of);prices=local_prices(symbol,as_of);latest=prices[-1] if prices else {};end=latest.get('trade_date');unit=latest.get('price_unit')
 technical={'symbol':symbol,'last_date':end,'last_price':latest.get('close'),'price_unit':unit,'market_source':latest.get('source'),'indicators':{},'session_change':{'available':False}};origins={};series={};dates={}
 if prices and coherent(prices[-2:]):technical['session_change']=session_price_change(pd.DataFrame([{**r,'date':r['trade_date']} for r in prices]),symbol=symbol,price_unit=unit,latest_date=end,source=latest.get('source'))
 names=('rsi','macd','macd_signal','macd_hist','ema20','ema50','ema200')
 snapshots=get_technical_snapshots_as_of(symbol,end_date=as_of,limit=520)
 for name in names:
  candidates=[]
  for job in jobs:
   t=job['bundle'].get('technical') or {};v=number((t.get('indicators') or {}).get(name));d=t.get('last_date')
   if v is not None and d:candidates.append({'value':v,'trade_date':d,'observed_at':job.get('finished_at') or job.get('created_at'),'job_id':job['id'],'table':'analysis_jobs','chart':job['bundle'].get('chart') or []})
  for r in snapshots:
   v=number(r.get(name))
   if v is not None and r.get('technical_version')=='technical-v1':candidates.append({'value':v,'trade_date':r['trade_date'],'observed_at':r.get('captured_at') or '', 'job_id':None,'table':'technical_snapshots','version':r.get('technical_version')})
  if not candidates:continue
  chosen=max(candidates,key=lambda r:(r['trade_date'],r['observed_at'] or ''));technical['indicators'][name]=chosen['value'];dates[name]=chosen['trade_date'];origins[name]={k:v for k,v in chosen.items() if k!='chart'}
  if chosen.get('chart'):series[name]=chosen['chart']
  else:
   bydate={r['trade_date']:r for r in prices}
   series[name]=[{'date':r['trade_date'],'close':bydate[r['trade_date']]['close'],name:r[name]} for r in snapshots if r['trade_date']<=chosen['trade_date'] and r['trade_date'] in bydate and r.get('technical_version')=='technical-v1' and number(r.get(name)) is not None]
 if not end:
  most_recent=max(dates.values(),default=None);technical['last_date']=most_recent;end=most_recent
 chart=[]
 for job in jobs:
  if job['bundle'].get('chart'):chart=job['bundle']['chart'];break
 benchmarks={x:local_prices(x,end) for x in ('VNINDEX','VN30')};monitor=price_window(prices,benchmarks) if prices else {'missing':{},'success':False}
 monitor.update(signal_status='not_run',technical_version='technical-v1')
 if monitor.get('start_date'):
  techs={r['trade_date']:r for r in snapshots if r.get('technical_version')=='technical-v1'};a=techs.get(monitor['start_date'],{});b=techs.get(monitor['end_date'],{})
  monitor.update(technical_score_start=a.get('technical_score'),technical_score_end=b.get('technical_score'),technical_score_change=b['technical_score']-a['technical_score'] if a.get('technical_score') is not None and b.get('technical_score') is not None else None)
 scoring=get_scoring_snapshot_as_of(symbol,end_date=end) if end else {};scoring=scoring or {}
 monitor.update(final_score=scoring.get('final_score'),scoring_trade_date=scoring.get('trade_date'),analyzed_at=scoring.get('captured_at'))
 with connection() as c:
  exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='recommendations'").fetchone();row=c.execute('SELECT * FROM recommendations WHERE symbol=? AND analysis_date=? ORDER BY id DESC LIMIT 1',(symbol,end)).fetchone() if exists and end else None
  if row:
   rec=decode(row['payload_json']) or {};monitor.update(signal_status='complete' if rec.get('success') and rec.get('system_action') else 'no_trigger' if rec.get('success') and rec.get('signals')==[] else 'incomplete',system_action=rec.get('system_action'),signal_created_at=row['created_at'])
 # Reuse computed five-session evidence already saved by analysis/EOD; never rerun indicators.
 monitor_candidates=[j['bundle'].get('monitor') or {} for j in jobs]
 with connection() as c:
  exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='exchange_eod_jobs'").fetchone()
  eod=c.execute("SELECT metrics_json FROM exchange_eod_jobs WHERE symbol=? AND state='complete' AND session_date=?",(symbol,end)).fetchone() if exists and end else None
  if eod:monitor_candidates.insert(0,(decode(eod['metrics_json']) or {}).get('monitor') or {})
 for saved in monitor_candidates:
  if saved.get('technical_version')!='technical-v1' or not monitor.get('start_date') or saved.get('start_date')!=monitor.get('start_date') or saved.get('end_date')!=monitor.get('end_date'):continue
  for key in ('technical_score_start','technical_score_end','technical_score_change','technical_score_origins','technical_version'):
   if saved.get(key) is not None:monitor[key]=saved[key]
  break
 financial_job=next((j for j in jobs if j['bundle'].get('fundamental') and (as_of==vn_now().date().isoformat() or str(j.get('finished_at') or j.get('created_at') or '9999')[:10]<=as_of)),None);f=copy.deepcopy(financial_job['bundle']['fundamental']) if financial_job else None
 # Reuse an already saved EOD valuation only for the identical financial denominators.
 # Do not reprice or substitute FHSC annual ratios here.
 if f:
  from decimal import Decimal,InvalidOperation
  with connection() as c:
   exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='exchange_eod_jobs'").fetchone()
   saved=c.execute("SELECT session_date,metrics_json FROM exchange_eod_jobs WHERE symbol=? AND state='complete' AND session_date<=? ORDER BY session_date DESC LIMIT 1",(symbol,as_of)).fetchone() if exists else None
  value=(decode(saved['metrics_json']) or {}).get('display_valuation') if saved else None
  for row in f.get('quarterly_valuation_ratios') or []:
   d=row.get('display_valuation') or {};eps=d.get('eps_ttm') or {};bvps=d.get('bvps') or {}
   if not value or str(row.get('period'))!=str(value.get('period')) or str(value.get('price_date') or '')<str((d.get('price') or {}).get('date') or ''):continue
   try:
    if Decimal(str(eps.get('value_decimal') if eps.get('value_decimal') is not None else eps.get('value')))!=Decimal(str(value.get('eps_ttm'))):continue
    if Decimal(str(bvps.get('value_decimal') if bvps.get('value_decimal') is not None else bvps.get('value')))!=Decimal(str(value.get('bvps'))):continue
   except (InvalidOperation,TypeError,ValueError):continue
   d['price']={**(d.get('price') or {}),'date':value['price_date'],'value_vnd':value.get('price_vnd'),'source':value.get('price_source'),'selection':'saved_exchange_eod'}
   for key in ('pe','pb'):d[key]={**(d.get(key) or {}),'value':value.get(key)}
   d['price_origin']='exchange_eod_jobs · dữ liệu đã lưu';row['display_valuation']=d
 source_job=jobs[0]['id'] if jobs else None
 payload={'symbol':symbol,'job_id':source_job,'state':jobs[0]['state'] if jobs else 'not_analyzed','financial_state':jobs[0]['financial_state'] if jobs else 'missing','technical':technical,'monitor':monitor,'scoring':scoring,'fundamental':f,'financial_origin_job':financial_job['id'] if financial_job else None,'selection_mode':'latest_saved','field_sources':{'price':{'trade_date':end,'table':'daily_prices','source':latest.get('source')},**origins},'lookup_data':{'timeframe':'1D','chart':chart,'indicator_spec':{'rsi':{'length':14,'frame':'1D'}},'indicator_dates':dates,'indicator_series':series,'monitor_prices':prices,'benchmarks':benchmarks}}
 payload['technical_score_latest']=next((r for r in sorted(snapshots,key=lambda r:r['trade_date'],reverse=True) if r.get('technical_version')=='technical-v1' and number(r.get('technical_score')) is not None),None)
 return payload

def source_rows(payload):
 t=payload.get('technical') or {};rows=[['Giá đóng cửa',t.get('last_price'),t.get('price_unit'),t.get('last_date'),'daily_prices / bản đang xem']]
 for k,v in (t.get('indicators') or {}).items():rows.append([k.upper() if k!='rsi' else 'RSI(14)',v,'điểm RSI' if k=='rsi' else 'đơn vị chỉ báo',(payload.get('lookup_data') or {}).get('indicator_dates',{}).get(k) or t.get('last_date'),(payload.get('field_sources') or {}).get(k,{}).get('table','bản phân tích')])
 m=payload.get('monitor') or {}
 for k,label in [('return_5d','Lợi suất cổ phiếu 5 phiên'),('vnindex_return_5d','Lợi suất VNINDEX'),('vn30_return_5d','Lợi suất VN30'),('relative_strength_vnindex','Vượt/kém VNINDEX'),('relative_strength_vn30','Vượt/kém VN30')]:rows.append([label,m.get(k),'điểm phần trăm' if 'relative' in k else '%',str(m.get('start_date'))+' → '+str(m.get('end_date')),'price_window / bản đang xem'])
 rows.append(['Tổng điểm của phiên',m.get('final_score'),'điểm',m.get('scoring_trade_date'),'scoring_snapshots'])
 for key,label in [('technical_score_start','Điểm kỹ thuật mốc đầu'),('technical_score_end','Điểm kỹ thuật mốc cuối'),('technical_score_change','Thay đổi điểm kỹ thuật')]:rows.append([label,m.get(key),'điểm',str(m.get('start_date'))+' → '+str(m.get('end_date')),'monitor đã lưu / technical_snapshots'])
 rows.append(['Tín hiệu của phiên',action_label(m.get('system_action')) if m.get('system_action') else m.get('signal_status'),'hành động',m.get('end_date'),'recommendations'])
 f=payload.get('fundamental') or {}
 for r in f.get('ratios') or []:
  for key,label,unit in [('pe','P/E','lần'),('pb','P/B','lần'),('eps','EPS','đồng/cp')]:rows.append([label+' năm '+str(r.get('year')),r.get(key),unit,str(r.get('year'))+' · ngày giá '+str(r.get('price_date') or 'chưa xác minh'),r.get('source') or 'FHSC'])
 for r in f.get('quarterly_valuation_ratios') or []:
  d=r.get('display_valuation') or {};date=(d.get('price') or {}).get('date') or 'chưa xác minh'
  for key,label,unit in [('pe','P/E TTM','lần'),('pb','P/B','lần'),('eps_ttm','EPS TTM ước tính' if (d.get('eps_ttm') or {}).get('kind')=='estimated' else 'EPS TTM','đồng/cp')]:rows.append([label,(d.get(key) or {}).get('value'),unit,str(r.get('period'))+' · ngày giá '+str(date),r.get('source') or d.get('input_origin') or 'BCTC/giá đã lưu'])
 return rows

def store_source(payload):
 summary={'symbol':payload['symbol'],'selection_mode':payload.get('selection_mode','snapshot'),'job_id':payload.get('job_id'),'rows':source_rows(payload),'financial_periods':[r.get('period') or r.get('year') for r in (payload.get('fundamental') or {}).get('quarterly_valuation_ratios',[])],'field_sources':payload.get('field_sources',{}),'snapshot_payload':{k:v for k,v in payload.items() if k!='source_record_id'}}
 raw=encode(summary);key=hashlib.sha256(raw.encode()).hexdigest()
 with connection() as c:
  c.execute('CREATE TABLE IF NOT EXISTS chat_source_records(id TEXT PRIMARY KEY,payload_json TEXT)');c.execute('INSERT OR IGNORE INTO chat_source_records VALUES(?,?)',(key,raw))
 return '/chat/source/'+key
