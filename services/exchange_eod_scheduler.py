"""Durable, conservative exchange EOD price jobs. Never loads financial/ML models."""
import atexit,json,os,sqlite3,threading
from contextlib import contextmanager
from datetime import datetime,timedelta,date
from pathlib import Path
from zoneinfo import ZoneInfo
from database import get_db_path,use_database,get_watchlist,get_holdings
from services.news_scheduler import ProcessFileLock
VN=ZoneInfo('Asia/Ho_Chi_Minh')
_MANAGERS={}

@contextmanager
def connect(path):
 c=sqlite3.connect(str(path),timeout=30);c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE IF NOT EXISTS exchange_eod_jobs(symbol TEXT,exchange TEXT,session_date TEXT,state TEXT,attempts INTEGER DEFAULT 0,next_at TEXT,attempted_at TEXT,data_date TEXT,message TEXT,phase TEXT,metrics_json TEXT,PRIMARY KEY(symbol,session_date))")
 try:
  columns={r[1] for r in c.execute("PRAGMA table_info(exchange_eod_jobs)")}
  if "metrics_json" not in columns:c.execute("ALTER TABLE exchange_eod_jobs ADD COLUMN metrics_json TEXT")
  yield c
  c.commit()
 except Exception:
  c.rollback();raise
 finally:c.close()

def settings():
 hose=datetime.strptime(os.getenv('EOD_HOSE_TIME','14:45'),'%H:%M').strftime('%H:%M')
 other=datetime.strptime(os.getenv('EOD_OTHER_TIME','15:00'),'%H:%M').strftime('%H:%M')
 return {'HOSE':hose,'HNX':other,'UPCOM':other}

def exchange(value):
 value=str(value or '').upper().strip()
 return {'HSX':'HOSE','HOSE':'HOSE','HNX':'HNX','UPCOM':'UPCOM','UPCoM'.upper():'UPCOM'}.get(value)

from services.trading_calendar import trading_day,read_calendar

class ExchangeEOD:
 def __init__(self,path=None,clock=None,calendar=None,fetch=None,resolve=None):
  self.path=Path(path or get_db_path()).resolve();self.clock=clock or (lambda:datetime.now(VN));self.calendar=calendar;self.fetch=fetch;self.resolve=resolve;self.stop=threading.Event();self.metadata_cache={};self.metadata_lock=threading.RLock()
  self.leader=ProcessFileLock(str(self.path)+'.exchange-eod-leader.lock');self.work=ProcessFileLock(str(self.path)+'.exchange-eod-work.lock')
  with connect(self.path):pass
 def universe(self):
  with use_database(self.path):return sorted({r['symbol'] for r in get_watchlist()+get_holdings()})
 def resolve_exchange(self,symbol):
  with self.metadata_lock:return self._resolve_exchange(symbol)
 def _resolve_exchange(self,symbol):
  if self.resolve:return exchange(self.resolve(symbol))
  cached=self.metadata_cache.get(symbol)
  if cached and (__import__('time').monotonic()-cached[0])<1800:return cached[1]
  with connect(self.path) as c:
   row=c.execute('SELECT exchange FROM instruments WHERE symbol=?',(symbol,)).fetchone()
  known=exchange(row[0]) if row else None
  if known:
   self.metadata_cache[symbol]=(__import__('time').monotonic(),known)
   return known
  from vnstock import Reference
  day=self.clock().astimezone(VN).date().isoformat()
  if getattr(self,'listing_day',None)!=day or __import__('time').monotonic()-getattr(self,'listing_at',0)>1800:
   self.listing_day=day;self.listing={};self.listing_at=__import__('time').monotonic();self.listing_error=None
   try:
    listing=Reference(os.getenv('EOD_REFERENCE_SOURCE','dnse')).equity.list()
    if 'symbol' in listing and 'exchange' in listing:self.listing={str(r['symbol']).upper():exchange(r['exchange']) for r in listing.to_dict(orient='records')}
   except Exception as exc:self.listing_error=type(exc).__name__
  if getattr(self,'listing',{}).get(symbol):
   known=self.listing[symbol];self.metadata_cache[symbol]=(__import__('time').monotonic(),known)
   with connect(self.path) as c:c.execute('UPDATE instruments SET exchange=? WHERE symbol=?',(known,symbol))
   return known
  frame=Reference(os.getenv('MARKET_DATA_SOURCE','fhsc')).company(symbol).info()
  for key in ('exchange','exchange_code','floor','stock_exchange','exchange_name','listing_exchange'):
   if key in frame:
    known=exchange(frame.iloc[0][key])
    if known:
     with connect(self.path) as c:c.execute('UPDATE instruments SET exchange=? WHERE symbol=?',(known,symbol))
     self.metadata_cache[symbol]=(__import__('time').monotonic(),known)
     return known
  self.metadata_cache[symbol]=(__import__('time').monotonic(),None)
  return None
 def enqueue(self,now=None,manual=False,symbols=None):
  now=(now or self.clock()).astimezone(VN);calendar=self.calendar if self.calendar is not None else read_calendar();count=0
  # Bounded catch-up; a price history request itself covers gaps beyond these sessions.
  codes=self.universe()
  if symbols is not None:codes=[code for code in codes if code in set(symbols)]
  for symbol in codes:
   try:market=self.resolve_exchange(symbol)
   except Exception as exc:self.metadata_cache[symbol]=(__import__('time').monotonic(),None);market=None;reason='Chưa xác minh được sàn: '+type(exc).__name__
   else:reason='Chưa xác minh được sàn từ metadata nguồn'+(' · Listing '+str(self.listing_error) if getattr(self,'listing_error',None) else '')
   for days in range(min(10,max(1,int(os.getenv('EOD_CATCHUP_DAYS','7'))))-1,-1,-1):
    day=now.date()-timedelta(days=days);is_open=trading_day(day,calendar)
    if is_open is False:continue
    due=settings().get(market,min(settings().values()))
    if day==now.date() and now.strftime('%H:%M')<due:continue
    state='queued' if market and is_open is True else 'calendar_unknown' if is_open is None else 'exchange_unknown'
    message='Chưa có lịch giao dịch đã xác minh cho '+day.isoformat() if is_open is None else reason if not market else 'Đang chờ cập nhật'
    with connect(self.path) as c:
     count+=c.execute('INSERT OR IGNORE INTO exchange_eod_jobs(symbol,exchange,session_date,state,next_at,message,phase) VALUES(?,?,?,?,?,?,?)',(symbol,market,day.isoformat(),state,now.isoformat(),message,'initial')).rowcount
     if market and is_open is True:c.execute("UPDATE exchange_eod_jobs SET state='queued',next_at=? WHERE symbol=? AND session_date=? AND state IN ('calendar_unknown','exchange_unknown')",(now.isoformat(),symbol,day.isoformat()))
     if manual:c.execute("UPDATE exchange_eod_jobs SET state='queued',next_at=?,attempts=0 WHERE symbol=? AND session_date=? AND state='complete' AND attempted_at<?",(now.isoformat(),symbol,day.isoformat(),(now-timedelta(seconds=60)).isoformat()))
     if manual:c.execute("UPDATE exchange_eod_jobs SET state='queued',next_at=?,attempts=0 WHERE symbol=? AND session_date=? AND state IN ('error','exhausted','calendar_unknown','exchange_unknown') AND ? IS NOT NULL AND ?=1",(now.isoformat(),symbol,day.isoformat(),market,is_open))
  return count
 def tick(self,now=None):
  real_tick=now is None
  now=(now or self.clock()).astimezone(VN)
  if not self.work.acquire():return
  try:
   self.enqueue(now)
   with connect(self.path) as c:
    # OS lock proves an older running owner has stopped; preserve prior stored prices.
    c.execute("UPDATE exchange_eod_jobs SET state='queued' WHERE state='running'")
    rows=c.execute("SELECT * FROM exchange_eod_jobs WHERE state IN ('queued','waiting','unconfirmed','error') AND next_at<=? ORDER BY session_date,symbol",(now.isoformat(),)).fetchall()
   fetched={};benchmark_loaded=False;subscribed=set(self.universe())
   for raw in rows:
    row=dict(raw)
    if row['symbol'] not in subscribed:continue
    market_day=trading_day(date.fromisoformat(row['session_date']),self.calendar if self.calendar is not None else read_calendar())
    if market_day is not True:
     with connect(self.path) as c:c.execute('UPDATE exchange_eod_jobs SET state=?,message=? WHERE symbol=? AND session_date=?',('market_closed' if market_day is False else 'calendar_unknown','Thị trường nghỉ giao dịch' if market_day is False else 'Chưa xác minh lịch giao dịch',row['symbol'],row['session_date']))
     continue
    if row['attempts']>=max(1,int(os.getenv('EOD_MAX_ATTEMPTS','4'))):
     with connect(self.path) as c:c.execute("UPDATE exchange_eod_jobs SET state='exhausted',message='Đã hết lượt thử tự động; giữ dữ liệu thành công trước' WHERE symbol=? AND session_date=?",(row['symbol'],row['session_date']))
     continue
    with connect(self.path) as c:
     claimed=c.execute("UPDATE exchange_eod_jobs SET state='running',attempts=attempts+1,attempted_at=? WHERE symbol=? AND session_date=? AND state IN ('queued','waiting','unconfirmed','error') AND next_at<=?",(now.isoformat(),row['symbol'],row['session_date'],now.isoformat())).rowcount
    if not claimed:continue
    try:
     from services.market_data_service import get_market_data_service
     from services.price_history_refresh import ingest_history
     from services.session_history import trade_day
     if row['symbol'] not in fetched:
      __import__('logging').getLogger(__name__).info('EOD price_fetch pid=%s symbol=%s session=%s attempt=%s',os.getpid(),row['symbol'],row['session_date'],row['attempts']+1)
      try:fetched[row['symbol']]=self.fetch(row['symbol']) if self.fetch else get_market_data_service().get_ohlcv(row['symbol'],days=525)
      except Exception as exc:fetched[row['symbol']]=exc
     frame=fetched[row['symbol']]
     if isinstance(frame,Exception):raise frame
     if frame.attrs.get('price_unit') not in ('thousand_vnd','vnd','VND'):raise ValueError('Unverified stock price unit')
     if 'symbol' in frame and any(str(x).upper()!=row['symbol'] for x in frame['symbol']):raise ValueError('Wrong symbol in source response')
     calendar=self.calendar if self.calendar is not None else read_calendar()
     frame=frame[frame['date'].map(lambda value: bool(trade_day(value)) and trading_day(date.fromisoformat(trade_day(value)),calendar) is not False)].copy()
     with use_database(self.path):accepted=ingest_history(row['symbol'],frame,now)
     found=[r for r in accepted if r['trade_date']==row['session_date']]
     raw_dates=[trade_day(v) for v in frame['date']]
     last=row['session_date'] if found else max([x for x in [row['data_date']]+[r['trade_date'] for r in accepted] if x],default=None)
     state='complete' if found else 'unconfirmed' if row['session_date'] in raw_dates else 'waiting'
     message='Đã cập nhật phiên '+row['session_date'] if found else 'Có nến đúng ngày nhưng nguồn chưa xác nhận hoàn tất' if state=='unconfirmed' else 'Chờ nguồn cập nhật phiên '+row['session_date']+'; chưa kết luận mã không giao dịch'
     metrics={'price_date':last,'technical_status':'not_calculated','signal_status':'not_run'}
     if found:
      metrics['no_trades']=all(float(r.get('volume',0))==0 for r in found)
      if metrics['no_trades']:message+=' · Nguồn báo khối lượng giao dịch bằng 0'
      with use_database(self.path):
       try:
        if not benchmark_loaded and not self.fetch:
         benchmark_loaded=True
         for index in ('VNINDEX','VN30'):
          try:ingest_history(index,get_market_data_service().get_ohlcv(index,days=30),now)
          except Exception:pass
        from monitoring.five_day_analyzer import analyze_symbol
        metrics['monitor']=analyze_symbol(row['symbol'],analysis_date=row['session_date'])
        metrics['technical_status']='calculated_from_ohlcv' if metrics['monitor'].get('technical_score_end') is not None else 'insufficient_history'
        # Reuse only financial evidence demonstrably available by the session.
        with connect(self.path) as c:
         exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='analysis_jobs'").fetchone()
         prior=c.execute("SELECT id,result_json,finished_at FROM analysis_jobs WHERE symbol=? AND state='complete' AND finished_at<? ORDER BY finished_at DESC LIMIT 1",(row['symbol'],row['session_date']+'T23:59:59+07:00')).fetchone() if exists else None
        if prior:
         old=json.loads(prior['result_json'] or '{}');financial=old.get('fundamental')
         if financial:
          from services.analysis_service import build_technical_bundle
          from screening.scoring_engine import score_stock
          from services.analysis_snapshot_service import persist_analysis_bundle
          cut=frame[frame['date'].astype(str).str[:10]<=row['session_date']].copy()
          tech,chart=build_technical_bundle(row['symbol'],history_frame=cut)
          if all(r.get('session_status')=='provider_closed' for r in found):tech.setdefault('session_change',{})['bar_final']=True
          # Display valuation reuses unrounded, dated financial evidence; annual ratios stay untouched.
          from decimal import Decimal,InvalidOperation
          ratios=financial.get('quarterly_valuation_ratios') or []
          if ratios:
           latest_ratio=max(ratios,key=lambda r:str(r.get('period','')))
           display=latest_ratio.get('display_valuation') or {}
           eps=display.get('eps_ttm') or {};bvps=display.get('bvps') or {}
           def denominator(item):
            try:return Decimal(str(item.get('value_decimal') or item.get('value')))
            except InvalidOperation:return None
           ev=denominator(eps);bv=denominator(bvps);price=Decimal(str(tech['last_price']))*(1000 if tech.get('price_unit')=='thousand_vnd' else 1)
           metrics['display_valuation']={'period':latest_ratio.get('period'),'price_date':tech['last_date'],'price_source':tech.get('market_source'),'price_vnd':str(price),'eps_ttm':str(ev) if ev is not None else None,'bvps':str(bv) if bv is not None else None,'pe':float(price/ev) if ev is not None and ev>0 else None,'pb':float(price/bv) if bv is not None and bv>0 else None,'financial_origin':'cached_verified_inputs','eps_method':eps.get('method'),'eps_window':eps.get('window'),'note':'Không thay tỷ số năm FHSC hoặc công thức scorer; chỉ tính định giá hiển thị bằng giá mới và mẫu số chưa làm tròn đã lưu.'}
          score=score_stock(row['symbol'],tech,financial)
          score['calculation_origin']={'kind':'exchange_eod_recomputed','financial_job':prior['id'],'financial_observed_at':prior['finished_at'],'price_date':row['session_date']}
          bundle={'success':True,'symbol':row['symbol'],'technical':tech,'chart':chart,'fundamental':financial,'scoring':score,'errors':{}}
          metrics['persistence']=persist_analysis_bundle(bundle,refresh_benchmarks=False)
          metrics['monitor']=bundle.get('monitor');metrics['signal_status']=metrics['monitor'].get('signal_status','not_run') if metrics.get('monitor') else 'not_run'
        else:metrics['scoring_reason']='Chưa có BCTC từ phân tích thành công đã được ghi nhận trước cuối phiên; không tự tải BCTC'
       except Exception as exc:metrics['derived_error']=type(exc).__name__
     if not found and row.get('metrics_json'):
      metrics=json.loads(row['metrics_json']);metrics['latest_attempt_state']=state
     with connect(self.path) as c:c.execute('UPDATE exchange_eod_jobs SET metrics_json=? WHERE symbol=? AND session_date=?',(json.dumps(metrics,ensure_ascii=False,default=str),row['symbol'],row['session_date']))
     phase=row['phase']
     if state=='complete' and row['exchange']=='HOSE' and row['session_date']==now.date().isoformat() and now.strftime('%H:%M')<'15:00':
      state='waiting';phase='reconcile';message='Đã có giá; chờ đối soát sau 15:00'
      if row['phase']!='reconcile':
       with connect(self.path) as c:c.execute('UPDATE exchange_eod_jobs SET attempts=0 WHERE symbol=? AND session_date=?',(row['symbol'],row['session_date']))
     next_at=(self.clock().astimezone(VN) if real_tick else now)+timedelta(seconds=max(60,int(os.getenv('EOD_RETRY_SECONDS','300'))))
     if phase=='reconcile' and now.strftime('%H:%M')<'15:00':next_at=now.replace(hour=15,minute=0,second=0,microsecond=0)
    except Exception as exc:
     state='error';last=row['data_date'];phase=row['phase'];message='Lần thử gần nhất gặp lỗi: '+type(exc).__name__;next_at=(self.clock().astimezone(VN) if real_tick else now)+timedelta(seconds=max(60,int(os.getenv('EOD_RETRY_SECONDS','300'))))
    if state in ('waiting','unconfirmed','error') and row['phase']!='historical_confirmation' and row['attempts']+1>=max(1,int(os.getenv('EOD_MAX_ATTEMPTS','4'))):
     if row['exchange']=='HOSE' and row['session_date']==now.date().isoformat() and now.strftime('%H:%M')<'15:00':phase='reconcile';next_at=now.replace(hour=15,minute=0,second=0,microsecond=0)
     else:phase='historical_confirmation';next_at=(now+timedelta(days=1)).replace(hour=0,minute=5,second=0,microsecond=0)
     with connect(self.path) as c:c.execute('UPDATE exchange_eod_jobs SET attempts=0 WHERE symbol=? AND session_date=?',(row['symbol'],row['session_date']))
    with connect(self.path) as c:c.execute('UPDATE exchange_eod_jobs SET state=?,data_date=?,message=?,next_at=?,phase=? WHERE symbol=? AND session_date=?',(state,last,message,next_at.isoformat(),phase,row['symbol'],row['session_date']))
  finally:self.work.release()
 def start(self):
  def run():
   while not self.stop.is_set():
    if self.leader.acquire():
     __import__('logging').getLogger(__name__).info('EOD leader pid=%s db=%s',os.getpid(),self.path)
     try:
      def register_due():
       while not self.stop.is_set():
        try:self.enqueue()
        except Exception as exc:__import__('logging').getLogger(__name__).error('EOD registration failed type=%s',type(exc).__name__)
        self.stop.wait(10)
      threading.Thread(target=register_due,name='exchange-eod-registration',daemon=True).start()
      while not self.stop.is_set():
       try:self.tick()
       except Exception as exc:__import__('logging').getLogger(__name__).error('EOD scheduler tick failed type=%s',type(exc).__name__)
       self.stop.wait(10)
     finally:self.leader.release()
    else:self.stop.wait(5)
  self.thread=threading.Thread(target=run,name='exchange-eod',daemon=True);self.thread.start();return self

def start_exchange_eod():
 if os.getenv('EOD_ENABLED','false').lower() not in ('1','true'):return None
 key=str(get_db_path())
 if key not in _MANAGERS:_MANAGERS[key]=ExchangeEOD().start()
 return _MANAGERS[key]

@atexit.register
def stop_all():
 for manager in _MANAGERS.values():manager.stop.set()
