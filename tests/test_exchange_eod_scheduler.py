import os,tempfile,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from database import init_db,add_watchlist,upsert_holding,get_daily_prices
from services.exchange_eod_scheduler import ExchangeEOD,connect,VN,trading_day,exchange
class ExchangeEODTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'qa.sqlite';self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(self.path),'EOD_CATCHUP_DAYS':'1','EOD_RETRY_SECONDS':'60'});self.env.start();init_db();self.calls=[];self.old=False;self.fail=set();self.final=False
  for s in ['HPG','SHS','VGI','ZZZ']:add_watchlist(s)
  upsert_holding('HPG',1,10)
  self.cal={'source':'QA verified calendar fixture','valid_from':'2026-12-01','valid_to':'2026-12-31','holidays':['2026-12-03']}
  self.m=ExchangeEOD(self.path,calendar=self.cal,fetch=self.fetch,resolve=lambda s:{'HPG':'HSX','SHS':'HNX','VGI':'UPCOM'}.get(s))
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def fetch(self,s):
  self.calls.append(s)
  if s in self.fail:raise TimeoutError('private token')
  d='2026-12-01' if self.old else '2026-12-02';f=pd.DataFrame([{'date':d,'open':10,'high':10,'low':10,'close':10,'volume':100,'is_final':self.final}]);f.attrs.update(provider='qa',price_unit='thousand_vnd');return f
 def tick(self,t):self.m.tick(datetime.fromisoformat('2026-12-02T'+t+':00').replace(tzinfo=VN))
 def rows(self):
  with connect(self.path) as c:return {r['symbol']:dict(r) for r in c.execute('select * from exchange_eod_jobs')}
 def test_four_clock_boundaries_union_unknown_and_no_duplicate(self):
  self.tick('14:44');self.assertEqual(self.calls,[]);self.tick('14:45');self.assertEqual(self.calls,['HPG']);self.assertEqual(self.rows()['ZZZ']['state'],'exchange_unknown');self.tick('14:59');self.assertNotIn('SHS',self.calls);self.tick('15:00');self.assertIn('SHS',self.calls);self.assertIn('VGI',self.calls)
 def test_old_then_new_unconfirmed_never_claims_final(self):
  self.old=True;self.tick('14:45');self.assertEqual(self.rows()['HPG']['state'],'waiting');self.old=False;self.tick('14:46');self.assertEqual(self.rows()['HPG']['state'],'unconfirmed');self.assertEqual(get_daily_prices('HPG')[-1]['trade_date'],'2026-12-01')
 def test_hose_reconciles_after_1500_and_upserts(self):
  self.final=True;self.tick('14:45');self.assertEqual(self.rows()['HPG']['phase'],'reconcile');self.tick('14:59');self.assertEqual(self.calls.count('HPG'),1)
  original=self.m.fetch
  def corrected(symbol):
   frame=original(symbol);frame['volume']=250;return frame
  self.m.fetch=corrected;self.tick('15:00');self.assertEqual(self.rows()['HPG']['state'],'complete');self.assertEqual(self.calls.count('HPG'),2);self.assertEqual(len(get_daily_prices('HPG')),1);self.assertEqual(get_daily_prices('HPG')[0]['volume'],250)
 def test_holiday_weekend_and_unknown_calendar(self):
  self.assertFalse(trading_day(datetime(2026,12,3).date(),self.cal));self.assertFalse(trading_day(datetime(2026,12,5).date(),self.cal));self.assertIsNone(trading_day(datetime(2027,1,4).date(),self.cal));self.m.calendar={};self.tick('15:00');self.assertEqual(self.calls,[])
 def test_one_error_does_not_block_others_and_restart_deduplicates(self):
  self.final=True;self.fail={'HPG'};self.tick('15:00');self.assertEqual(self.rows()['HPG']['state'],'error');self.assertEqual(self.rows()['SHS']['state'],'complete');self.assertNotIn('private',str(self.rows()));self.m=ExchangeEOD(self.path,calendar=self.cal,fetch=self.fetch,resolve=lambda s:{'HPG':'HOSE','SHS':'HNX','VGI':'UPCOM'}.get(s));before=len(self.calls);self.tick('15:00');self.assertEqual(len(self.calls),before)
 def test_manual_and_second_worker_share_work_lock(self):
  self.m.enqueue(datetime(2026,12,2,15,tzinfo=VN),manual=True);self.assertTrue(self.m.work.acquire())
  try:ExchangeEOD(self.path,calendar=self.cal,fetch=self.fetch,resolve=lambda s:'HOSE').tick(datetime(2026,12,2,15,tzinfo=VN));self.assertEqual(self.calls,[])
  finally:self.m.work.release()

 def test_startup_1450_only_hose_due_today(self):
  self.final=True;self.tick('14:50');self.assertEqual(self.calls,['HPG']);self.assertNotIn('SHS',self.rows())
 def test_manual_late_reconciliation_does_not_duplicate_same_session(self):
  self.final=True;self.tick('15:00');before=len(get_daily_prices('HPG'));now=datetime(2026,12,2,15,10,tzinfo=VN);self.m.enqueue(now,manual=True);self.m.tick(now);self.assertEqual(len(get_daily_prices('HPG')),before);self.assertEqual(self.rows()['HPG']['state'],'complete')
 def test_unknown_exchange_and_calendar_do_not_claim_no_trades(self):
  self.tick('15:00');self.assertEqual(self.rows()['ZZZ']['state'],'exchange_unknown');self.assertNotIn('ZZZ',self.calls)
 def test_new_analysis_only_symbol_is_not_subscribed(self):
  from database import upsert_instrument
  upsert_instrument({'symbol':'FPT','instrument_type':'STOCK','exchange':'HOSE'});self.tick('15:00');self.assertNotIn('FPT',self.calls)

 def test_zero_volume_is_reported_only_after_confirmed_bar(self):
  original=self.m.fetch
  def no_trades(symbol):
   f=original(symbol);f['volume']=0;return f
  self.m.fetch=no_trades;self.final=True;self.tick('15:00');self.assertIn('khối lượng giao dịch bằng 0',self.rows()['HPG']['message'])

 def test_adapter_preserves_only_explicit_final_flags(self):
  from data.providers.vnstock_provider import _standardize
  self.final=True;f=self.fetch('HPG');r=_standardize(f,'vnstock6:fhsc');self.assertIs(r.to_dict('records')[0]['is_final'],True)

 def test_manual_price_route_enqueues_and_never_fetches_in_request(self):
  from app import create_app
  with patch.dict(os.environ,{'EOD_ENABLED':'true'}),patch('services.exchange_eod_scheduler.start_exchange_eod',return_value=self.m):
   client=create_app().test_client();first=client.post('/api/prices/refresh',json={});second=client.post('/api/prices/refresh',json={});self.assertEqual(first.status_code,202);self.assertEqual(second.status_code,202);self.assertEqual(self.calls,[]);self.assertTrue(client.get('/api/eod/status').json['enabled'])
 def test_registration_still_accepts_hnx_when_price_worker_busy(self):
  import threading
  entered=threading.Event();release=threading.Event();original=self.m.fetch
  def block(symbol):entered.set();release.wait(3);return original(symbol)
  self.m.fetch=block;thread=threading.Thread(target=lambda:self.tick('14:45'));thread.start()
  try:
   self.assertTrue(entered.wait(2));self.m.enqueue(datetime(2026,12,2,15,tzinfo=VN));self.assertEqual(self.rows()['SHS']['state'],'queued')
  finally:release.set();thread.join(5)

 def test_price_snapshot_cannot_clear_verified_exchange(self):
  from database import upsert_instrument
  import sqlite3
  upsert_instrument({'symbol':'HPG','exchange':'HOSE'});upsert_instrument({'symbol':'HPG','source':'analysis_page'})
  with connect(self.path) as c:self.assertEqual(c.execute("SELECT exchange FROM instruments WHERE symbol='HPG'").fetchone()[0],'HOSE')

 def test_old_source_retry_exhaustion_gets_one_bounded_overnight_phase(self):
  with patch.dict(os.environ,{'EOD_MAX_ATTEMPTS':'1'}):
   self.old=True;self.tick('15:00');self.assertEqual(self.rows()['HPG']['phase'],'historical_confirmation');self.assertEqual(self.rows()['HPG']['attempts'],0)
   self.old=False;self.m.tick(datetime(2026,12,3,0,6,tzinfo=VN));self.assertEqual(self.rows()['HPG']['state'],'complete')

 def test_hose_always_gets_post_1500_check_even_with_small_retry_budget(self):
  with patch.dict(os.environ,{'EOD_MAX_ATTEMPTS':'1'}):
   self.old=True;self.tick('14:45');self.assertEqual(self.rows()['HPG']['phase'],'reconcile');self.assertIn('15:00',self.rows()['HPG']['next_at'])
