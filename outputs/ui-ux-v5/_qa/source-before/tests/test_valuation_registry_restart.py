import unittest,json,subprocess,sys
from pathlib import Path
class RegistryRestartTests(unittest.TestCase):
 def test_new_interpreters_read_persistent_reviewed_inputs(self):
  root=Path(__file__).resolve().parents[1]
  code="""import json
from services.valuation_ttm_display import evidence_records
from services.quarterly_display_valuation import calculate_quarterly_valuation
assert evidence_records.cache_info().currsize==0
records=evidence_records()
print(json.dumps({s:calculate_quarterly_valuation(s,'2026-Q3','2026-Q3',{'last_price':p,'last_date':'2026-11-20','price_unit':'thousand_vnd'},[],records) for s,p in [('PVD',16.2),('HPG',20.45)]}))"""
  for _ in range(2):
   result=json.loads(subprocess.check_output([sys.executable,'-c',code],cwd=root,text=True,encoding='utf8'))
   for symbol,eps,pe,pb in [('PVD',975.4242317055515,16.60815824892307,.8744448053324632),('HPG',3250.806682912722,6.290746265378293,1.16037595268988)]:
    r=result[symbol];self.assertAlmostEqual(r['eps_ttm']['value'],eps);self.assertAlmostEqual(r['pe']['value'],pe);self.assertAlmostEqual(r['pb']['value'],pb);self.assertIn('Bổ sung',r['eps_ttm']['source']);self.assertEqual(r['eps_ttm']['evidence']['shares']['effective_date'],'2026-09-30')

 def test_persistent_hpg_flask_endpoint(self):
  import tempfile,os,copy
  from unittest.mock import patch
  from app import create_app
  from services.valuation_statement_inputs import collect_valuation_inputs
  import pandas as pd
  fixture=json.loads((Path(__file__).parent/'fixtures/hpg_valuation_missing_replay.json').read_text(encoding='utf8'))['payload']
  with patch('services.price_history_refresh.refresh_universe',return_value={}),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}),patch('services.analysis_service._fundamental_summary',return_value=copy.deepcopy(fixture['fundamental'])),patch('services.analysis_service.build_technical_bundle',return_value=(fixture['technical'],fixture['chart'])),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG','is_bank':False}),patch('fundamental.get_quarterly_valuation_ratios',return_value=[]),patch('services.fundamental_data_service.load_finance_table',return_value=pd.DataFrame()):
   response=create_app().test_client().get('/api/analysis-data/HPG?chart_days=90');self.assertEqual(response.status_code,200);self.payload=response.get_json()
  r=self.payload['fundamental']['quarterly_valuation_ratios'][0]['display_valuation'];self.assertEqual(r['input_origin'],'reviewed_record');self.assertAlmostEqual(r['pe']['value'],6.290746265378293);self.assertEqual(self.payload['scoring']['components']['fundamental']['score'],77)
