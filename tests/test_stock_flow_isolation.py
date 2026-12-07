import unittest,os,json,tempfile,subprocess,sys
from pathlib import Path
from unittest.mock import patch
from services.runtime_checks import stock_runtime_error

class StockIsolationTests(unittest.TestCase):
 def test_wrong_sdk_is_not_reported_as_fhsc_outage(self):
  from app import create_app
  with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}),patch('services.runtime_checks.version',side_effect=lambda n:'4.0.7' if n=='vnstock' else '0.1.2'),patch('services.screener_service.collect_one_symbol') as collect:
   client=create_app().test_client()
   for method,url,kwargs in [('get','/api/analysis-data/HPG',{}),('post','/api/screener/run',{'json':{'symbols':'ACB,HPG,PVD'}})]:
    response=getattr(client,method)(url,**kwargs);self.assertEqual(response.status_code,503);self.assertEqual(response.get_json()['reason'],'stock_runtime_incompatible')
   collect.assert_not_called()
 def test_partial_errors_are_visible_and_all_errors_keep_previous_result(self):
  import services.screener_service as service
  with tempfile.TemporaryDirectory() as tmp,patch.object(service,'CACHE_DIR',Path(tmp)/'cache'),patch.object(service,'WEB_RESULT_PATH',Path(tmp)/'latest.json'),patch.object(service,'_enrich_relative_strength',return_value={}):
   good={'symbol':'HPG','eligible':True,'final_score':65,'last_price':20}
   bad={'symbol':'PVD','eligible':False,'final_score':None,'last_price':None,'error':'FHSC HTTP503'}
   with patch.object(service,'collect_one_symbol',side_effect=[good,bad]):r=service.run_web_screener('HPG,PVD',delay_seconds=0)
   self.assertEqual(r['data_status'],'partial');self.assertEqual(len(r['data']),2);self.assertEqual(r['errors'][0]['symbol'],'PVD');previous=service.WEB_RESULT_PATH.read_text()
   with patch.object(service,'collect_one_symbol',return_value=bad):r=service.run_web_screener('PVD',delay_seconds=0)
   self.assertEqual(r['data_status'],'unavailable');self.assertIsNone(r['data'][0]['final_score']);self.assertEqual(service.WEB_RESULT_PATH.read_text(),previous)
 def test_stock_routes_work_with_ml_imports_blocked(self):
  code=r"""
import sys,importlib.abc,os,tempfile,json
from unittest.mock import patch
class BlockML(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname.split('.')[0] in {'torch','transformers','underthesea'}:raise ModuleNotFoundError('ML intentionally unavailable',name=fullname)
sys.meta_path.insert(0,BlockML())
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}):
 from app import create_app
 client=create_app().test_client()
 assert not any(n in sys.modules for n in ['torch','transformers','underthesea'])
 with patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG'}),patch('services.analysis_service.build_technical_bundle',return_value=({'symbol':'HPG','last_price':20,'last_date':'2026-11-20'},[{'date':'2026-11-20','close':20}])),patch('routes.features.run_web_screener',return_value={'success':True,'data':[]}):
  for _ in range(2):
   assert client.get('/api/analysis-data/HPG?scope=technical').status_code==200
   assert client.post('/api/screener/run',json={'symbols':'HPG'}).status_code==200
   response=client.post('/api/ai/sentiment/predict',json={'text':'HPG tăng trưởng'})
   assert response.status_code==503,response.get_json()
   assert response.get_json()['reason']=='inference_dependency_missing'
 print('PASS app startup and stock APIs independent of absent ML before/after sentiment failure')
"""
  result=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=90)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)

 def test_empty_financial_cache_does_not_hide_source_recovery(self):
  from batch_collect import get_cached_or_fetch,cache_file_path,save_json
  from unittest.mock import Mock
  with tempfile.TemporaryDirectory() as tmp:
   folder=Path(tmp);path=cache_file_path(folder,'HPG','fundamental')
   save_json(path,{'ratios':[],'income':[],'score':{'score':None}})
   fetch=Mock(return_value={'ratios':[{'pe':13}]})
   result=get_cached_or_fetch('HPG','fundamental',folder,100,False,fetch)
   fetch.assert_called_once();self.assertEqual(result['ratios'][0]['pe'],13)
   fetch.reset_mock();get_cached_or_fetch('HPG','fundamental',folder,100,False,fetch);fetch.assert_not_called()

 def test_price_errors_return_structured_status_without_fake_numbers(self):
  from app import create_app
  from services.market_data_service import MarketDataError
  with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/db'}),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG'}):
   client=create_app().test_client()
   for reason,message in [('market_rate_limited','FHSC429'),('market_source_unavailable','FHSC503'),('market_source_unavailable','FHSC timeout')]:
    with patch('services.analysis_service.build_technical_bundle',side_effect=MarketDataError(reason,message)):
     r=client.get('/api/analysis-data/HPG?scope=technical');self.assertEqual(r.status_code,502);b=r.get_json();self.assertEqual(b['reason'],reason);self.assertIsNone(b['technical']);self.assertEqual(b['chart'],[])
