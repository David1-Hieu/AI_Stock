import unittest,json,tempfile,os
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import fundamental
from services.fundamental_data_service import VnstockDataFundamentalService

FIXTURE=json.loads((Path(__file__).parent/'fixtures/pvd_finance_replay.json').read_text(encoding='utf-8'))
class QuarterlyValuationTests(unittest.TestCase):
 def test_period_sort_and_missing_values(self):
  frame=pd.DataFrame([{'year':2025,'quarter':4,'pe':10,'pb':.8,'eps':100},{'year':2026,'quarter':3,'pe':None,'pb':.99665,'eps':None}]);frame.attrs['provider']='vnstock6:fhsc'
  with patch.object(fundamental,'_load_finance_table',return_value=frame) as load:
   rows=fundamental.get_quarterly_valuation_ratios('PVD');load.assert_called_once_with('PVD','ratio','quarter','vi')
  self.assertEqual(rows[0]['period'],'2026-Q3');self.assertIsNone(rows[0]['pe']);self.assertIsNone(rows[0]['eps']);self.assertEqual(rows[0]['pb'],.99665)
  self.assertIsNone(rows[0]['eps_definition']);self.assertIsNone(rows[0]['price_date'])
 def test_empty_quarter_never_falls_back_to_year(self):
  with patch.object(fundamental,'_load_finance_table',return_value=pd.DataFrame()) as load:
   self.assertEqual(fundamental.get_quarterly_valuation_ratios('PVD'),[]);self.assertEqual(load.call_count,1)
 def test_gateway_request_cache_separates_quarter_and_year(self):
  from flask import Flask
  class Equity:
   def ratio(self,period):return pd.DataFrame([{'year':2026 if period=='quarter' else 2025,'quarter':3 if period=='quarter' else None,'pe':1}])
  with Flask(__name__).test_request_context('/'),patch.dict(os.environ,{'FUNDAMENTAL_DATA_SOURCE':'fhsc'}),patch('vnstock.Fundamental') as provider:
   provider.return_value.equity.return_value=Equity();gateway=VnstockDataFundamentalService()
   a=gateway.load_table('PVD','ratio','quarter');b=gateway.load_table('PVD','ratio','year');gateway.load_table('PVD','ratio','quarter');gateway.load_table('PVD','ratio','year')
   self.assertEqual(provider.call_count,2);self.assertEqual(a.iloc[0]['year'],2026);self.assertEqual(b.iloc[0]['year'],2025)
 def test_endpoint_replay_preserves_scoring_and_annual_contract(self):
  from app import create_app
  calls=[]
  def load(symbol,table,period,lang='vi'):
   calls.append((table,period))
   if table+':'+period not in FIXTURE['frames']:return pd.DataFrame()
   f=FIXTURE['frames'][table+':'+period];df=pd.DataFrame(f['rows']);df.attrs.update(f['attrs']);return df
  with patch('services.price_history_refresh.refresh_universe',return_value={}),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/ui.db'}),patch.object(fundamental,'_FINANCE_TABLE_CACHE',{}),patch.object(fundamental,'_service_load_finance_table',side_effect=load),patch('services.fundamental_data_service.load_finance_table',side_effect=load),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'PVD','is_bank':False}),patch('services.analysis_service.build_technical_bundle',return_value=(FIXTURE['technical'],FIXTURE['chart'])):
   b=create_app().test_client().get('/api/analysis-data/PVD?chart_days=90').get_json()
  self.payload=b
  f=b['fundamental'];q=next(r for r in f['quarterly_valuation_ratios'] if r['period']=='2026-Q3')
  self.assertEqual(q['pb'],.99665);self.assertIsNone(q['pe']);self.assertIsNone(q['eps'])
  self.assertEqual(round(q['eps_ttm']['value']),975);self.assertEqual(q['eps_ttm']['kind'],'estimated')
  self.assertAlmostEqual(q['display_valuation']['pe']['value'],16.60815824892307);self.assertAlmostEqual(q['display_valuation']['pb']['value'],.8744448053324632)
  for k in ['pe','pb','eps','year']:self.assertEqual(f['ratios'][0][k],FIXTURE['before_fundamental']['ratios'][0][k])
  self.assertEqual(f['revenue_yoy'],25.01);self.assertEqual(f['profit_yoy'],-70.5);self.assertEqual(len(f['income']),4)
  self.assertEqual(b['scoring'],FIXTURE['before_scoring']);self.assertEqual(calls.count(('ratio','quarter')),1)
