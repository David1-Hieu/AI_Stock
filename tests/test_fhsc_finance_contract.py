import unittest,os
from unittest.mock import Mock,patch
from types import SimpleNamespace
import pandas as pd
from flask import Flask
from services.fundamental_data_service import VnstockDataFundamentalService
from services.bank_financial_metrics import get_bank_financial_metrics
class FHSCFinanceTests(unittest.TestCase):
 def test_request_cache_reuses_tables_and_isolates_requests(self):
  method=Mock(return_value=pd.DataFrame({'item':['Revenue'],'2025-Q4':[100]}))
  factory=Mock(return_value=SimpleNamespace(equity=lambda s:SimpleNamespace(income_statement=method)))
  app=Flask(__name__);service=VnstockDataFundamentalService()
  with patch.dict(os.environ,{'FUNDAMENTAL_DATA_SOURCE':'fhsc'}),patch.dict('sys.modules',{'vnstock':SimpleNamespace(Fundamental=factory)}):
   with app.test_request_context():
    a=service.load_table('ACB','income','quarter');a.iloc[0,1]=999
    b=service.load_table('ACB','income','quarter');self.assertEqual(b.iloc[0,1],100)
    self.assertEqual(method.call_count,1)
   with app.test_request_context():service.load_table('ACB','income','quarter')
  self.assertEqual(method.call_count,2)
  method.assert_called_with(period='quarter',lang='vi',format='wide')
 def test_ratio_rows_percent_and_explicit_annual_period(self):
  service=Mock()
  service.load_table.side_effect=[pd.DataFrame({'year':[2026],'quarter':[3],'pe':[None],'roe':[None]}),pd.DataFrame({'year':[2025],'pe':[7.890057],'roe':[17.5577],'roa':[1.2],'eps':[3041.8]})]
  with patch('services.bank_financial_metrics.get_fundamental_data_service',return_value=service):r=get_bank_financial_metrics('ACB')
  self.assertEqual(r['period'],'2025');self.assertEqual(r['roe'],17.5577);self.assertEqual(r['roa'],1.2)
  self.assertIn('2026-Q3',r['period_note'])
if __name__=='__main__':unittest.main()
