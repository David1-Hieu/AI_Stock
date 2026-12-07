import os,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import pandas as pd
from monitoring.five_day_analyzer import analyze_symbol
from services.price_history_refresh import ingest_history
from database import init_db,save_recommendation
class MonitorReconstructionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'qa.sqlite')});self.env.start();init_db()
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def prices(self,n):
  from services.trading_calendar import read_calendar,trading_day
  dates=[d for d in pd.bdate_range(end='2026-11-30',periods=n+40) if trading_day(d.date(),read_calendar()) is not False][-n:];close=[10+i*.02 for i in range(n)];df=pd.DataFrame({'date':dates,'open':close,'high':[x+.1 for x in close],'low':[x-.1 for x in close],'close':close,'volume':[1000]*n});df.attrs.update(provider='qa',price_unit='thousand_vnd');ingest_history('PVD',df)
 def test_first_analysis_reconstructs_two_points_without_finance_or_future(self):
  self.prices(520);r=analyze_symbol('PVD',analysis_date='2026-11-30');self.assertEqual(r['start_date'],'2026-11-20');self.assertEqual(r['technical_score_origins'],{'start':'recomputed_ohlcv','end':'recomputed_ohlcv'});self.assertEqual(r['technical_score_change'],0)
 def test_missing_history_has_precise_reason(self):
  self.prices(6);r=analyze_symbol('PVD');self.assertIsNone(r['technical_score_change']);self.assertIn('2026-11-20',r['missing']['technical_start'])
 def test_midnight_recommendation_uses_trade_date_not_created_date(self):
  self.prices(6);save_recommendation({'symbol':'PVD','analysis_date':'2026-11-30','window_sessions':5,'success':True,'system_action':'WATCH','analyzed_at':'2026-12-01T03:01:00+07:00'});r=analyze_symbol('PVD');self.assertEqual(r['system_action'],'WATCH');self.assertEqual(r['signal_status'],'complete')
 def test_failed_rules_not_treated_as_no_trigger(self):
  self.prices(6);save_recommendation({'symbol':'PVD','analysis_date':'2026-11-30','window_sessions':5,'success':False,'system_action':'WAIT_FOR_DATA'});self.assertEqual(analyze_symbol('PVD')['signal_status'],'incomplete')

 def test_completed_rules_without_action_and_empty_triggers(self):
  self.prices(6);save_recommendation({'symbol':'PVD','analysis_date':'2026-11-30','window_sessions':5,'success':True,'signals':[]});self.assertEqual(analyze_symbol('PVD')['signal_status'],'no_trigger')
