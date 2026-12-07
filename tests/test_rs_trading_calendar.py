import unittest
from unittest.mock import patch
from services.session_history import price_window,closed_rows

class RSTradingCalendarTests(unittest.TestCase):
 def rows(self,dates,unit='thousand_vnd'):
  return [dict(trade_date=d,close=100+i,source='fhsc',price_unit=unit,adjustment_basis='provider_default:fhsc') for i,d in enumerate(dates)]
 def test_legacy_holiday_bar_does_not_shift_stock_window(self):
  dates=['2026-11-23','2026-11-24','2026-11-25','2026-11-26','2026-11-27','2026-11-30','2026-12-01']
  stock=self.rows(dates);bench=self.rows([d for d in dates if d!='2026-11-24'],'point')
  result=price_window(stock,{'VNINDEX':bench,'VN30':bench},now='2026-12-02')
  self.assertEqual(result['start_date'],'2026-11-23');self.assertEqual(result['end_date'],'2026-12-01')
  self.assertEqual(result['window_price_points'],6);self.assertNotIn('2026-11-24',result['aligned_dates'])
  self.assertIsNotNone(result['relative_strength_vnindex']);self.assertIsNotNone(result['relative_strength_vn30'])
 def test_missing_actual_session_is_not_filled_or_shifted(self):
  dates=['2026-11-23','2026-11-25','2026-11-26','2026-11-27','2026-11-30','2026-12-01']
  result=price_window(self.rows(dates),{'VNINDEX':self.rows(dates[1:],'point')},now='2026-12-02')
  self.assertIsNone(result['relative_strength_vnindex']);self.assertIn('2026-11-23',result['missing']['relative_strength_vnindex'])
 def test_unknown_calendar_does_not_discard_historical_source_bar(self):
  with patch('services.trading_calendar.read_calendar',return_value={}):
   self.assertEqual(len(closed_rows(self.rows(['2026-11-24']),now='2026-12-02')),1)
 def test_ingestion_does_not_store_known_holiday(self):
  import tempfile,os,pandas as pd
  from pathlib import Path
  from database import use_database,get_daily_prices
  from services.price_history_refresh import ingest_history
  with tempfile.TemporaryDirectory() as d,use_database(Path(d)/'qa.sqlite'):
   f=pd.DataFrame([dict(date=x,open=10,high=10,low=10,close=10,volume=1) for x in ['2026-11-23','2026-11-24','2026-11-25']]);f.attrs.update(provider='fhsc',price_unit='thousand_vnd')
   ingest_history('NEW',f,now='2026-12-02')
   self.assertEqual([r['trade_date'] for r in get_daily_prices('NEW',10)],['2026-11-23','2026-11-25'])
