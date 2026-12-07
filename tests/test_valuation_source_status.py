import unittest,json,copy,tempfile,os
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from flask import Flask
from services.fundamental_data_service import VnstockDataFundamentalService
from services.valuation_statement_inputs import ValuationInputRecords
from services.quarterly_display_valuation import calculate_quarterly_valuation

class SourceStatusTests(unittest.TestCase):
 def test_gateway_503_not_cached_then_success_then_cache(self):
  from vnstock_oapi.errors import SourceError
  with Flask(__name__).test_request_context('/'),patch.dict(os.environ,{'FUNDAMENTAL_DATA_SOURCE':'fhsc'}),patch('vnstock.Fundamental') as provider:
   method=provider.return_value.equity.return_value.income_statement
   method.side_effect=[SourceError('Unavailable',http_status=503),pd.DataFrame([{'id':'X','unit':'VND','2026-Q3':1}])]
   service=VnstockDataFundamentalService()
   failed=service.load_table('HPG','income','quarter');self.assertEqual(failed.attrs['fetch']['status'],'source_error');self.assertEqual(failed.attrs['fetch']['http_status'],503)
   success=service.load_table('HPG','income','quarter');cached=service.load_table('HPG','income','quarter')
   self.assertEqual(success.attrs['fetch']['origin'],'direct_api');self.assertEqual(cached.attrs['fetch']['origin'],'request_cache');self.assertEqual(method.call_count,2)
 def test_503_cannot_be_reported_as_missing_source_field(self):
  records=ValuationInputRecords([],{'income':{'status':'source_error','table':'income','http_status':503},'balance':{'status':'source_error','table':'balance','http_status':503}})
  r=calculate_quarterly_valuation('HPG','2026-Q3','2026-Q3',{},[],records)
  for key in ['eps_ttm','bvps','pe','pb']:
   self.assertIsNone(r[key]['value']);self.assertIn('503',r[key]['reason']);self.assertIn('Chưa thể xác định nguồn thiếu trường',r[key]['reason'])
 def test_official_hpg_fixture_endpoint_not_live_api(self):
  from app import create_app
  folder=Path(__file__).parent/'fixtures'
  fixture=json.loads((folder/'hpg_official_valuation.json').read_text(encoding='utf8'))
  original=json.loads((folder/'hpg_valuation_missing_replay.json').read_text(encoding='utf8'))['payload']
  with patch('services.price_history_refresh.refresh_universe',return_value={}),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db.sqlite'}),patch('services.analysis_service._fundamental_summary',return_value=copy.deepcopy(original['fundamental'])),patch('services.analysis_service.build_technical_bundle',return_value=(original['technical'],original['chart'])),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG','is_bank':False}),patch('fundamental.get_quarterly_valuation_ratios',return_value=[]),patch('services.valuation_statement_inputs.collect_valuation_inputs',return_value=ValuationInputRecords([fixture['record']],{'income':{'status':'replay','origin':'official_pdf'},'balance':{'status':'replay','origin':'official_pdf'}})):
   response=create_app().test_client().get('/api/analysis-data/HPG?chart_days=90');self.assertEqual(response.status_code,200);payload=response.get_json()
  self.payload=payload
  r=payload['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']
  self.assertAlmostEqual(r['eps_ttm']['value'],3250.806682912722);self.assertAlmostEqual(r['pe']['value'],6.290746265378293);self.assertAlmostEqual(r['pb']['value'],1.16037595268988)
  self.assertEqual(r['input_origin'],'official_pdf_replay');self.assertEqual(r['price']['date'],'2026-11-20');self.assertEqual(r['eps_ttm']['kind'],'estimated')
  self.assertEqual(payload['scoring']['components']['fundamental']['score'],77);self.assertEqual(payload['fundamental']['ratios'],original['fundamental']['ratios'])
  self.assertEqual(payload['fundamental']['revenue_yoy'],original['fundamental']['revenue_yoy'])
