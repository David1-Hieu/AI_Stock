import unittest,json,tempfile,os
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from services.derived_financial_metrics_safe import calculate_derived_metrics, income_yoy, latest_income_row, REVENUE, yoy_growth

class YoYPeriodTests(unittest.TestCase):
 def test_truncated_unordered_history_preserves_full_history_yoy(self):
  rows=[{'period':'2026-Q1','revenue':9}, {'period':'2026-Q3','revenue':20,'revenue_growth_yoy':25.01,'profit_growth_yoy':-70.5}, {'period':'2025-Q4','revenue':10}, {'period':'2026-Q2','revenue':10}]
  m=calculate_derived_metrics({'income':rows});self.assertEqual(m['revenue_yoy'],25.01);self.assertEqual(m['profit_yoy'],-70.5)
 def test_zero_valid(self):
  rows=[{'period':'2026-Q3','revenue_growth_yoy':0}];self.assertEqual(income_yoy(rows,rows[0],'revenue_growth_yoy',REVENUE),0)
 def test_legacy_recompute_exact_year_quarter(self):
  rows=[{'period':'2025-Q3','revenue':100},{'period':'2026-Q2','revenue':500},{'period':'2026-Q3','revenue':125}]
  self.assertEqual(income_yoy(rows,latest_income_row(rows),'revenue_growth_yoy',REVENUE),25)
 def test_missing_or_zero_base(self):
  for rows in [[{'period':'2026-Q3','revenue':20}],[{'period':'2026-Q3','revenue':20},{'period':'2025-Q3','revenue':0}]]:
   self.assertIsNone(income_yoy(rows,latest_income_row(rows),'revenue_growth_yoy',REVENUE))
 def test_negative_base_uses_absolute_denominator(self):
  self.assertEqual(yoy_growth(-50,-100),50);self.assertEqual(yoy_growth(50,-100),150);self.assertEqual(yoy_growth(-150,-100),-50)
 def test_explicit_null_not_replaced_or_older_period_used(self):
  rows=[{'period':'2026-Q3','revenue_growth_yoy':None,'revenue':20},{'period':'2025-Q3','revenue':10,'revenue_growth_yoy':99}]
  self.assertIsNone(income_yoy(rows,latest_income_row(rows),'revenue_growth_yoy',REVENUE))
  from screening.scoring_engine import score_fundamental_quality
  self.assertIsNone(score_fundamental_quality({'income':rows})['metrics']['revenue_growth_yoy'])
 def test_negative_base_comment_and_score_use_same_period(self):
  from fundamental import score_fundamentals
  rows=[{'period':'2026-Q3','revenue':125,'net_income':-50},{'period':'2025-Q3','revenue':100,'net_income':-100}]
  m=calculate_derived_metrics({'income':rows});score=score_fundamentals('TEST',ratios=[{'pe':15}],income=rows,balance={})
  self.assertEqual(m['profit_yoy'],50);self.assertIn('50.00%',score['summary_vi']);self.assertIn('Biến động LNST toàn doanh nghiệp YoY 2026-Q3',score['summary_vi'])
  self.assertEqual(score['breakdown']['profit_growth_yoy'],20)
 def test_pvd_endpoint_replay(self):
  import fundamental
  from app import create_app
  fixture=json.loads((Path(__file__).parent/'fixtures/pvd_finance_replay.json').read_text(encoding='utf-8'));calls=[]
  def load(symbol,table,period,lang='vi'):
   calls.append((table,period));f=fixture['frames'][table+':'+period];df=pd.DataFrame(f['rows']);df.attrs.update(f['attrs']);return df
  with patch('services.price_history_refresh.refresh_universe',return_value={}),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/test.db'}),patch.object(fundamental,'_FINANCE_TABLE_CACHE',{}),patch.object(fundamental,'_service_load_finance_table',side_effect=load),patch('services.valuation_statement_inputs.collect_valuation_inputs',return_value=[]),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'PVD','is_bank':False}),patch('services.analysis_service.build_technical_bundle',return_value=(fixture['technical'],fixture['chart'])):
   response=create_app().test_client().get('/api/analysis-data/PVD?chart_days=90');self.assertEqual(response.status_code,200);b=response.get_json();f=b['fundamental']
   self.assertEqual(f['revenue_yoy'],25.01);self.assertEqual(f['profit_yoy'],-70.5);self.assertEqual(f['growth_period'],'2026-Q3');self.assertEqual(len(f['income']),4)
   self.assertEqual(f['ratios'][0]['pe'],15.17);self.assertEqual(f['ratios'][0]['pb'],.94);self.assertEqual(f['ratios'][0]['eps'],1868.45);self.assertEqual(f['ratios'][0]['year'],'2025');self.assertEqual(f['ratios'][0]['source'],'vnstock6:fhsc')
   self.assertIn('-70.50%',f['score']['summary_vi']);self.assertEqual(f['score']['score'],fixture['before_fundamental']['score']['score']);self.assertEqual(b['scoring']['final_score'],fixture['before_scoring']['final_score']);self.assertEqual(len(calls),5)
   self.replayed=b
