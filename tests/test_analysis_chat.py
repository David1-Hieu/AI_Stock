import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from services.analysis_jobs import connection,initialize,read_job,register,encode
from agent.analysis_chat import freeze_view,ask_analysis,select_evidence,template
from agent.ollama_client import OllamaConnectionError

class AnalysisChatTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'qa.sqlite'),'AI_STOCK_MANAGED_RUN':'0','NEWS_SCHEDULER_ENABLED':'false','EOD_ENABLED':'false'});self.env.start();initialize()
  self.bundle={'symbol':'PVD','technical':{'last_date':'2026-12-01','last_price':16.2,'price_unit':'thousand_vnd','market_source':'fhsc'},'monitor':{'start_date':'2026-11-23','end_date':'2026-12-01','technical_score_start':30,'technical_score_end':30,'technical_score_change':0,'signal_status':'no_trigger'},'fundamental':{'quarterly_valuation_ratios':[{'period':'2026-Q3','display_valuation':{'eps_ttm':{'value':975.424,'kind':'estimated','window':'Q4/2025 – Q3/2026'},'pe':{'value':16.608},'pb':{'value':.874445},'price':{'date':'2026-11-20','source':'fhsc'}}}],'ratios':[{'year':2025,'eps':1868,'pe':15.17,'pb':.94,'source':'fhsc'}]}}
  self.view={'job':{'id':'old','symbol':'PVD','state':'complete','revision':1,'financial_state':'complete'},'result':self.bundle}
  with connection() as c:self.id=freeze_view(c,self.view)
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def ask(self,**kw):return ask_analysis({'analysis_context_id':self.id,'message':'Giải thích định giá','suggestion':'valuation','valuation_mode':'quarter','valuation_period':'2026-Q3',**kw})
 def test_quarter_and_year_keep_independent_labels(self):
  q,status=self.ask();self.assertEqual(status,200);self.assertIn('EPS TTM ước tính 975',q['answer']);self.assertIn('P/E TTM ước tính',q['answer']);self.assertIn('Q4/2025',q['answer'])
  y,_=self.ask(valuation_mode='year',valuation_period='2025');self.assertIn('1.868',y['answer']);self.assertIn('15,17',y['answer']);self.assertIn('Ngày giá FHSC chưa xác minh',y['answer']);self.assertNotIn('TTM ước tính',y['answer'])
 def test_old_context_never_reads_new_result(self):
  self.bundle['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']['eps_ttm']['value']=1
  with connection() as c:new=freeze_view(c,{**self.view,'job':{**self.view['job'],'revision':2}})
  self.assertNotEqual(new,self.id);answer,_=self.ask();self.assertIn('975',answer['answer'])
 def test_zero_and_missing_score_endpoints(self):
  e=select_evidence({**self.bundle,'financial_state':'complete'},'quarter',None,'monitor');self.assertIn('0,0 điểm',template(e,'monitor'));e['monitor']['technical_score_start']=None;e['monitor']['technical_score_change']=None;self.assertIn('Thiếu điểm tại mốc đầu',template(e,'monitor'))
 def test_no_source_calls_or_ollama_for_suggestions(self):
  with patch('services.market_data_service.get_market_data_service',side_effect=AssertionError('source forbidden')),patch('fundamental.get_fundamental_summary',side_effect=AssertionError('finance forbidden')),patch('agent.analysis_chat.get_client',side_effect=OllamaConnectionError('offline')):
   answer,status=self.ask();self.assertEqual(status,200);self.assertEqual(answer['method'],'template')
 def test_missing_quarter_does_not_use_annual(self):
  answer,_=self.ask(valuation_period='2020-Q1');self.assertIn('Chưa có bản ghi',answer['answer']);self.assertNotIn('1.868',answer['answer'])
 def test_free_question_retry_and_scoped_followup(self):
  client=Mock();client.chat.return_value='Theo bản ghi, dữ liệu chưa đủ để xác nhận phương pháp FireAnt.'
  self.ask()
  with patch('agent.analysis_chat.get_client',return_value=client):
   a,status=self.ask(message='Vì sao vậy?',suggestion=None);self.assertEqual(status,200);self.assertEqual(a['method'],'ollama');messages=client.chat.call_args.args[0];self.assertIn('975',str(messages));self.assertIn('valuation',str(messages))
  with patch('agent.analysis_chat.get_client',side_effect=OllamaConnectionError('offline')):
   a,status=self.ask(message='Vì sao vậy?',suggestion=None);self.assertEqual(status,503);self.assertTrue(a['retryable'])
 def test_history_does_not_leak_across_mode(self):
  self.ask();client=Mock();client.chat.return_value='Kỳ năm 2025.'
  with patch('agent.analysis_chat.get_client',return_value=client):self.ask(message='Giải thích EPS',suggestion=None,valuation_mode='year',valuation_period='2025')
  self.assertEqual(len(client.chat.call_args.args[0]),2)
 def test_partial_view_freezes_only_available_parts(self):
  view={'job':{**self.view['job'],'state':'running','financial_state':'running'},'technical_result':{'technical':self.bundle['technical']}}
  with connection() as c:identity=freeze_view(c,view)
  answer,_=self.ask(analysis_context_id=identity);self.assertIn('Tài chính đang tải',answer['answer'])
 def test_zero_annual_eps_is_not_missing(self):
  self.bundle['fundamental']['ratios'][0]['eps']=0
  e=select_evidence(self.bundle,'year','2025','valuation');self.assertIn('EPS 0 đồng/cp',template(e,'valuation'))
 def test_endpoint_uses_only_server_identity(self):
  from app import create_app
  client=create_app().test_client()
  answer=client.post('/api/chat',json={'page':'analysis','analysis_context_id':self.id,'message':'Giải thích định giá','suggestion':'valuation','valuation_mode':'year','valuation_period':'2025','symbol':'ACB','eps':999})
  self.assertEqual(answer.status_code,200);self.assertEqual(answer.json['context']['symbol'],'PVD');self.assertIn('1.868',answer.json['answer']);self.assertEqual(client.post('/api/chat',json={'page':'analysis','analysis_context_id':'missing','message':'test'}).status_code,409)

 def test_score_why_does_not_invent_indicator_causes(self):
  with patch('agent.analysis_chat.get_client',side_effect=AssertionError('no unsupported model attribution')):
   answer,status=self.ask(message='Vì sao điểm kỹ thuật thay đổi?',suggestion=None)
  self.assertEqual(status,200);self.assertEqual(answer['method'],'template');self.assertIn('Chưa có đóng góp',answer['answer']);self.assertIn('0,0 điểm',answer['answer'])

 def test_direct_price_and_ratio_lookup_does_not_load_model(self):
  with patch('agent.analysis_chat.get_client',side_effect=AssertionError('no generation for lookups')):
   answer,status=self.ask(message='P/E hiện tại trên màn hình là bao nhiêu?',suggestion=None);self.assertEqual(status,200);self.assertEqual(answer['method'],'lookup');self.assertIn('16,61',answer['answer'])
   answer,status=self.ask(message='Giá đóng cửa phiên này là bao nhiêu?',suggestion=None);self.assertEqual(status,200);self.assertIn('16,20',answer['answer']);self.assertIn('2026-12-01',answer['answer'])

 def test_annual_model_cannot_link_latest_screen_price_to_fhsc_ratios(self):
  client=Mock();client.model='qwen3:4b-instruct-2507-q4_K_M';client.chat.return_value='P/E 15,17 dùng giá phiên 2026-12-01.'
  with patch('agent.analysis_chat.get_client',return_value=client):
   answer,status=self.ask(message='Giải thích EPS năm và ngày giá P/E',suggestion=None,valuation_mode='year',valuation_period='2025')
  self.assertEqual(status,200);self.assertEqual(answer['method'],'template');self.assertIn('Ngày giá FHSC chưa xác minh',answer['answer']);self.assertNotIn('2026-12-01',client.chat.call_args.args[0][-1]['content'])
