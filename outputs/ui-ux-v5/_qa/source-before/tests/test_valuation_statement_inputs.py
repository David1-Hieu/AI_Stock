import unittest,copy
import pandas as pd
from unittest.mock import patch
from services.valuation_statement_inputs import normalize_inputs
from services.quarterly_display_valuation import calculate_quarterly_valuation

class SourceInputsTests(unittest.TestCase):
 def frames(self):
  income=pd.DataFrame([{'id':'IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY','unit':'VND','2025-Q4':1000,'2026-Q1':2000,'2026-Q2':3000,'2026-Q3':4000}])
  balance=pd.DataFrame([{'id':'BS_ORDINARY_SHARES_OUTSTANDING','unit':'shares','2026-Q3':100}, {'id':'BS_EQUITY','unit':'VND','2026-Q3':20000},{'id':'BS_MINORITY_INTEREST','unit':'VND','2026-Q3':2000},{'id':'BS_PREFERRED_SHARES_EQUITY','unit':'VND','2026-Q3':0}])
  for f in [income,balance]:f.attrs={'provider':'test:synthetic','valuation_metadata':{'scope':'consolidated','flow_basis':'quarter','accounting_basis_id':'same-reviewed-basis'}}
  return income,balance
 def calc(self,i,b):
  records=normalize_inputs('HPG',i,b)
  return calculate_quarterly_valuation('HPG','2026-Q3','2026-Q3',{'last_price':2,'last_date':'2026-11-20','price_unit':'thousand_vnd'},[],records)
 def test_general_gateway_inputs_and_precision(self):
  i,b=self.frames();r=self.calc(i,b)
  self.assertEqual(r['eps_ttm']['value'],100);self.assertEqual(r['pe']['value'],20);self.assertAlmostEqual(r['pb']['value'],2000/180)
  self.assertEqual(r['input_origin'],'gateway');self.assertEqual(r['period_end'],'2026-09-30');self.assertIsNone(r['published_at']);self.assertFalse(r['backtest_eligible'])
 def test_missing_quarter_keeps_pb(self):
  i,b=self.frames();i=i.drop(columns='2025-Q4');r=self.calc(i,b)
  self.assertIsNone(r['pe']['value']);self.assertIsNotNone(r['pb']['value']);self.assertIn('2025-Q4',r['pe']['reason'])
 def test_negative_eps_visible_but_pe_missing(self):
  i,b=self.frames();i['2026-Q3']=-10000;r=self.calc(i,b)
  self.assertEqual(r['eps_ttm']['value'],-40);self.assertIsNone(r['pe']['value']);self.assertIsNotNone(r['pb']['value'])
 def test_share_change_uses_end_count_and_estimate(self):
  i,b=self.frames();b.loc[b.id=='BS_ORDINARY_SHARES_OUTSTANDING','2026-Q3']=200;r=self.calc(i,b)
  self.assertEqual(r['eps_ttm']['value'],50);self.assertEqual(r['eps_ttm']['kind'],'estimated');self.assertEqual(r['pe']['label'],'P/E TTM ước tính')
 def test_unknown_scope_basis_or_units_not_inferred(self):
  for field in ['scope','flow_basis','accounting_basis_id']:
   i,b=self.frames();i.attrs['valuation_metadata'].pop(field);r=self.calc(i,b);self.assertIsNone(r['eps_ttm']['value']);self.assertTrue(r['missing_inputs'])
  i,b=self.frames();b.loc[b.id=='BS_ORDINARY_SHARES_OUTSTANDING','unit']='VND';r=self.calc(i,b);self.assertIsNone(r['eps_ttm']['value']);self.assertIsNone(r['pb']['value'])
 def test_ytd_subtraction_and_missing_predecessor(self):
  i,b=self.frames();i['2025-Q3']=5000;i['2025-Q4']=6000;i['2026-Q2']=5000;i['2026-Q3']=9000;i.attrs['valuation_metadata']['flow_basis']='ytd';r=self.calc(i,b)
  self.assertEqual(r['eps_ttm']['value'],100)
  i=i.drop(columns='2025-Q3');self.assertIsNone(self.calc(i,b)['eps_ttm']['value'])
 def test_no_cross_symbol_record(self):
  i,b=self.frames();records=normalize_inputs('HPG',i,b)
  self.assertIsNone(calculate_quarterly_valuation('ACB','2026-Q3','2026-Q3',{},[],records)['eps_ttm']['value'])

 def test_missing_income_metadata_does_not_remove_valid_balance(self):
  i,b=self.frames();i.attrs['valuation_metadata']={};r=self.calc(i,b)
  self.assertIsNone(r['eps_ttm']['value']);self.assertIsNotNone(r['pb']['value'])

 def test_hpg_endpoint_recorded_summary_and_incomplete_source(self):
  import json,tempfile,os
  from pathlib import Path
  from app import create_app
  fixture=json.loads((Path(__file__).parent/'fixtures/hpg_valuation_missing_replay.json').read_text(encoding='utf8'))
  original=fixture['payload']
  def load(symbol,table,period,lang='vi'):
   f=pd.DataFrame(fixture['income_excerpt'] if table=='income' else []);f.attrs['provider']='vnstock6:fhsc';return f
  with patch('services.price_history_refresh.refresh_universe',return_value={}),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/test.db'}),patch('services.analysis_service._fundamental_summary',return_value=copy.deepcopy(original['fundamental'])),patch('services.analysis_service.build_technical_bundle',return_value=(original['technical'],original['chart'])),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG','is_bank':False}),patch('fundamental.get_quarterly_valuation_ratios',return_value=[]),patch('services.valuation_statement_inputs.evidence_records',return_value=[]),patch('services.fundamental_data_service.load_finance_table',side_effect=load):
   response=create_app().test_client().get('/api/analysis-data/HPG?chart_days=90')
   self.assertEqual(response.status_code,200);payload=response.get_json()
  self.payload=payload
  q=payload['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']
  self.assertEqual(q['period'],'2026-Q3');self.assertEqual(q['input_origin'],'gateway');self.assertIsNone(q['pe']['value']);self.assertIsNone(q['pb']['value']);self.assertTrue(q['missing_inputs'])
  self.assertEqual(payload['fundamental']['ratios'],original['fundamental']['ratios'])
  self.assertEqual(payload['scoring']['components']['fundamental']['score'],77)
 def test_gateway_cache_separates_symbol_and_period(self):
  from flask import Flask
  from services.fundamental_data_service import VnstockDataFundamentalService
  import os
  with Flask(__name__).test_request_context('/'),patch.dict(os.environ,{'FUNDAMENTAL_DATA_SOURCE':'fhsc'}),patch('vnstock.Fundamental') as provider:
   provider.return_value.equity.return_value.balance_sheet.side_effect=lambda **kwargs:pd.DataFrame([{'period':kwargs['period']}])
   gateway=VnstockDataFundamentalService()
   for _ in range(2):
    for symbol in ['PVD','HPG']:
     for period in ['quarter','year']:gateway.load_table(symbol,'balance',period)
   self.assertEqual(provider.call_count,4)
