import unittest,copy
from unittest.mock import patch
from tests import test_global_chat as global_tests
from services.chat_prompts import prompts
from services.chat_conversations import create,submit,read
from services.analysis_jobs import connection,encode
from database import upsert_holding,add_watchlist,upsert_daily_price
class ChatPromptsTests(unittest.TestCase):
 setUp=global_tests.GlobalChatTests.setUp
 tearDown=global_tests.GlobalChatTests.tearDown
 def test_dashboard_no_deictic_or_model(self):
  add_watchlist('HPG');upsert_holding('PVD',1,10)
  with patch('agent.ollama_client.get_client',side_effect=AssertionError('no model')):r=prompts({'page':'dashboard'})
  self.assertGreaterEqual(len(r['suggestions']),2);self.assertTrue(all('mã này' not in p['label'] for p in r['suggestions']))
 def test_actual_stock_and_no_valuation_when_missing(self):
  r=prompts({'page':'analysis','symbol':'HPG'});self.assertIn('HPG',r['opening']);self.assertTrue(all('PVD' not in p['label'] for p in r['suggestions']));self.assertFalse(any('P/E' in p['label'] for p in r['suggestions']))
 def test_empty_portfolio_has_no_position_ranking(self):
  r=prompts({'page':'portfolio'});self.assertIn('trống',r['opening']);self.assertFalse(any('Vị thế nào' in p['label'] for p in r['suggestions']))
 def test_article_summary_and_number_action(self):
  with patch('services.chat_prompts.newsdb.article',return_value={'id':1,'summary':'Lợi nhuận 100 tỷ'}):r=prompts({'article_id':1,'page':'news'})
  self.assertEqual(r['suggestions'][0]['action']['action'],'summary');self.assertEqual(r['suggestions'][1]['action']['article_id'],1)
 def test_followup_names_other_index_and_new_page_overrides(self):
  state={'topic':'stock','symbol':'PVD','market_state':{'last_indices':['VNINDEX']}}
  
  with patch('services.chat_prompts.saved_context',return_value={'symbol':'PVD','technical':{},'monitor':{'start_date':'2026-11-23','end_date':'2026-12-01','relative_strength_vn30':0}}):r=prompts({'page':'analysis','symbol':'PVD','analysis_context_id':'ready'},state,{'evidence':{'relative':{'start_date':'2026-11-23'}}})
  self.assertEqual(r['suggestions'][0]['label'],'Còn so với VN30?')
  r=prompts({'page':'analysis','symbol':'HPG'},state,{'evidence':{'relative':{'start_date':'2026-11-23'}}});self.assertFalse(any(p['label']=='Còn so với VN30?' for p in r['suggestions']))
 def test_followup_freezes_endpoints_even_if_new_prices_arrive(self):
  first,_=submit(self.key,{'message':'PVD so với VNINDEX trong 5 phiên?'});e=first['response']['evidence']['relative']
  for code in ['PVD','VNINDEX','VN30']:upsert_daily_price({'symbol':code,'trade_date':'2026-12-02','close':999,'source':'fhsc','price_unit':'vnd' if code=='PVD' else 'point','adjustment_basis':'provider_default:fhsc','session_status':'provider_closed'})
  second,_=submit(self.key,{'message':'Còn so với VN30?'});m=second['response']['evidence']['relative'];self.assertEqual(m['start_date'],e['start_date']);self.assertEqual(m['end_date'],e['end_date'])
 def test_article_retry_keeps_question(self):
  from agent.global_chat import resolve
  with patch('agent.global_chat.newsdb.article',return_value={'id':11,'title':'Tin','symbol':'HPG'}):r,_=resolve('Hỏi lại',{}, {},{'kind':'article','article_id':11,'action':'ask','message':'Riêng quý hay lũy kế?'})
  self.assertEqual(r['body']['message'],'Riêng quý hay lũy kế?')
 def test_prompts_endpoint_usage_and_no_extra_turn(self):
  from app import create_app
  r=create_app().test_client().post('/api/chat/conversations/'+self.key+'/prompts',json={'page':'portfolio'})
  self.assertEqual(r.status_code,200);self.assertTrue(all(v==0 for v in r.json['usage'].values()));self.assertEqual(read(self.key)['turns'],[])

 def test_no_index_prompt_when_only_dates_without_relative_metric(self):
  payload={'symbol':'PVD','technical':{'indicators':{'rsi':0}},'monitor':{'start_date':'2026-11-23','end_date':'2026-12-01'}}
  with patch('services.chat_prompts.saved_context',return_value=payload):r=prompts({'page':'analysis','symbol':'PVD','analysis_context_id':'fixture'})
  self.assertFalse(any('VN30' in x['label'] or 'VNINDEX' in x['label'] for x in r['suggestions']));self.assertTrue(any('RSI của PVD đang' in x['label'] for x in r['suggestions']))
 def test_previous_rsi_prompt_needs_matching_spec_and_history(self):
  p={'symbol':'PVD','technical':{'last_date':'2026-12-01','indicators':{'rsi':50}},'monitor':{'start_date':'2026-11-23','end_date':'2026-12-01','relative_strength_vn30':0},'lookup_data':{'indicator_spec':{'rsi':{'length':14,'frame':'1D'}},'chart':[{'date':'2026-11-30','close':17,'rsi':53},{'date':'2026-12-01','close':16.95,'rsi':50}]}}
  with patch('services.chat_prompts.saved_context',return_value=p):r=prompts({'page':'analysis','symbol':'PVD','analysis_context_id':'fixture'})
  self.assertTrue(any('RSI của PVD thay đổi' in x['label'] for x in r['suggestions']));self.assertTrue(any('VN30' in x['label'] for x in r['suggestions']));self.assertLessEqual(len(r['suggestions']),3)
  p['lookup_data']['indicator_spec']['rsi']['length']=7
  with patch('services.chat_prompts.saved_context',return_value=p):r=prompts({'page':'analysis','symbol':'PVD','analysis_context_id':'fixture'})
  self.assertFalse(any('RSI của PVD thay đổi' in x['label'] for x in r['suggestions']))

 def test_missing_immediately_previous_rsi_does_not_skip_to_older_session(self):
  p={'symbol':'PVD','technical':{'last_date':'2026-12-01','indicators':{'rsi':50}},'lookup_data':{'timeframe':'1D','indicator_spec':{'rsi':{'length':14,'frame':'1D'}},'chart':[{'date':'2026-11-27','close':17,'rsi':49},{'date':'2026-11-30','close':17.2,'rsi':None},{'date':'2026-12-01','close':16.95,'rsi':50}]}}
  with patch('services.chat_prompts.saved_context',return_value=p):r=prompts({'page':'analysis','symbol':'PVD','analysis_context_id':'fixture'})
  self.assertTrue(any('đang ở mức nào' in x['label'] for x in r['suggestions']));self.assertFalse(any('thay đổi' in x['label'] for x in r['suggestions']))

class ChatLanguageTests(unittest.TestCase):
 def test_summary_schema_is_not_misread_as_market_lookup(self):
  from agent.chat_language import present
  r={'answer':'PVD có tổng điểm 63,4 ở phiên 02/12/2026.','evidence':{'symbol':'PVD','price':{'last_price':16.9,'last_date':'2026-12-02'}}}
  self.assertEqual(present(r)['answer'],r['answer'])
 def test_monitor_points_not_replaced_with_price_only(self):
  from agent.chat_language import present
  r={'answer':'Điểm kỹ thuật 24,0 → 50,0; thay đổi 26,0 điểm.','evidence':{'symbol':'PVD','price':{'last_price':16.9,'last_date':'2026-12-02'},'monitor':{'technical_score_change':26}}}
  self.assertIn('26,0 điểm',present(r)['answer'])
 def test_market_zero_and_date_remain_verified(self):
  from agent.chat_language import present
  r={'answer':'old','evidence':{'symbol':'PVD','indicators':{'rsi':{'value':0,'date':'2026-12-02'}}}}
  self.assertIn('0,00',present(r)['answer']);self.assertIn('02/12/2026',present(r)['answer']);self.assertEqual(r['evidence']['indicators']['rsi']['date'],'2026-12-02')
 def test_missing_comparison_reason_is_not_lost(self):
  from agent.chat_language import present
  r={'answer':'old','evidence':{'symbol':'PVD','price':{'last_price':16.9,'date':'2026-12-02','price_unit':'thousand_vnd','change':{'available':False,'reason':'Thiếu phiên 30/11/2026'}}}}
  self.assertIn('Thiếu phiên 30/11/2026',present(r)['answer'])

class ChatLoadingContextTests(unittest.TestCase):
 def test_this_session_does_not_fall_back_to_latest_while_view_loads(self):
  from agent.global_chat import resolve
  with patch('agent.global_chat.saved_context',return_value=None),patch('agent.global_chat.symbols_in',return_value=[]),patch('agent.global_chat.load_stock',side_effect=AssertionError('must not choose latest')):
   r,_=resolve('RSI phiên này là bao nhiêu?',{'symbol':'PVD','topic':'stock'},{'page':'analysis','symbol':'PVD'})
  self.assertTrue(r['data_pending']);self.assertIn('đợi dữ liệu',r['answer'])
 def test_loading_suggestion_names_latest_explicitly(self):
  from services.chat_prompts import prompts
  with patch('services.chat_prompts.get_holdings',return_value=[]),patch('services.chat_prompts.get_watchlist',return_value=[]),patch('services.chat_prompts.saved_context',return_value=None),patch('services.chat_prompts.load_stock',return_value={'technical':{'last_price':16.2}}):r=prompts({'page':'analysis','symbol':'PVD'})
  self.assertEqual(len(r['suggestions']),1);self.assertIn('mới nhất đã lưu',r['suggestions'][0]['message'])
