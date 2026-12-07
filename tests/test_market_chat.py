import unittest,copy,tempfile,os
from pathlib import Path
from unittest.mock import patch,Mock
from agent.market_lookup import answer_lookup
from agent.analysis_chat import num,freeze_view,ask_analysis
from services.analysis_jobs import connection,initialize,encode
from agent.ollama_client import OllamaConnectionError
DATES=['2026-11-23','2026-11-25','2026-11-26','2026-11-27','2026-11-30','2026-12-01']
def payload():
 chart=[dict(date=d,close=100+i,open=110,rsi=50+i,macd=.1*i,ema20=90+i,ema50=95+i) for i,d in enumerate(DATES)]
 stocks=[dict(trade_date=r['date'],close=r['close'],source='fhsc',price_unit='vnd',adjustment_basis='provider_default:fhsc') for r in chart]
 bench={code:[dict(trade_date=d,close=100+i*step,source='fhsc',price_unit='point',adjustment_basis='provider_default:fhsc') for i,d in enumerate(DATES)] for code,step in [('VNINDEX',.6),('VN30',1.2)]}
 return dict(symbol='PVD',job_id='old-job',technical=dict(last_date=DATES[-1],last_price=105,price_unit='vnd',market_source='fhsc',trend='GIẢM',indicators=dict(rsi=55,macd=.5,ema20=95,ema50=100,ema200=120),session_change=dict(available=True,date=DATES[-1],close=105,previous_date=DATES[-2],previous_close=104,delta=1,delta_pct=100/104,delta_vnd=1)),monitor=dict(start_date=DATES[0],end_date=DATES[-1],required_sessions=5,return_5d=5,vnindex_return_5d=3,vn30_return_5d=6,relative_strength_vnindex=2,relative_strength_vn30=-1,missing={}),lookup_data=dict(timeframe='1D',indicator_spec={'rsi':{'length':14,'frame':'1D'}},chart=chart,monitor_prices=stocks,benchmarks=bench))
class MarketFactsTests(unittest.TestCase):
 def ask(self,text,p=None,state=None):return answer_lookup(p or payload(),text,state or {},num)
 def test_rsi_current_and_prior(self):
  r=self.ask('RSI mã này bao nhiêu?');self.assertIn('55,00',r['answer']);self.assertIn('RSI(14)',r['answer']);self.assertIn('1D',r['answer'])
  r=self.ask('RSI tăng hay giảm so với phiên trước?');self.assertIn('tăng 1,00',r['answer']);self.assertEqual(r['evidence']['indicators']['rsi']['previous_date'],'2026-11-30')
 def test_rsi_missing_prior_still_latest(self):
  p=payload();p['lookup_data']['chart']=[];r=self.ask('RSI tăng hay giảm so với phiên trước?',p);self.assertIn('55,00',r['answer']);self.assertIn('thiếu mốc',r['answer'])
 def test_mismatched_rsi_period_does_not_compare(self):
  p=payload();p['lookup_data']['indicator_spec']['rsi']['length']=7;r=self.ask('RSI tăng hay giảm?',p);self.assertTrue(r['evidence']['indicators']['rsi']['previous_missing'])
 def test_rsi_threshold_boundaries_and_zero(self):
  for v,region in [(0,'quá bán'),(30,'trung tính'),(70,'trung tính'),(71,'quá mua')]:
   p=payload();p['technical']['indicators']['rsi']=v;self.assertIn(region,self.ask('RSI đang thế nào?',p)['answer'])
 def test_macd_ema_registry(self):
  r=self.ask('MACD và EMA20 EMA50 EMA200 thế nào?');self.assertEqual(set(r['evidence']['indicators']),{'macd','ema20','ema50','ema200'})
 def test_session_increase_is_not_ta_trend_or_candle_color(self):
  r=self.ask('Phiên đó tăng bao nhiêu?');self.assertIn('+1 đồng/cp',r['answer']);self.assertIn('2026-11-30',r['answer']);self.assertNotIn('GIẢM',r['answer'])
 def test_friday_is_relative_to_analysis_session(self):
  r=self.ask('So với thứ Sáu tuần trước thì sao?');self.assertEqual(r['evidence']['price']['change']['previous_date'],'2026-11-27');self.assertIn('+2 đồng/cp',r['answer'])
 def test_non_session_date_reports_actual_previous_date(self):
  r=self.ask('Giá so với ngày 29/11/2026?');self.assertIn('2026-11-27',r['answer']);self.assertIn('ngày yêu cầu 2026-11-29',r['answer'])
 def test_explicit_date_missing_does_not_use_newer_price(self):
  r=self.ask('Giá so với ngày 01/01/2025?');self.assertIn('thiếu giá',r['answer'])
 def test_stock_positive_but_weaker_than_vn30(self):
  r=self.ask('Trong 5 phiên mã này mạnh hơn hay yếu hơn VNINDEX và VN30?');self.assertIn('+5,00%',r['answer']);self.assertIn('kém VN30 1,00 điểm phần trăm',r['answer'])
 def test_one_missing_index_keeps_other(self):
  p=payload();p['monitor'].update(vn30_return_5d=None,relative_strength_vn30=None);r=self.ask('So với VNINDEX và VN30?',p);self.assertIn('vượt VNINDEX 2,00',r['answer']);self.assertIn('chưa đủ VN30',r['answer'])
 def test_verified_difference_only_does_not_invent_return(self):
  p=payload();p['monitor']['vn30_return_5d']=None;r=self.ask('So với VN30?',p);self.assertIn('kém VN30 1,00',r['answer']);self.assertNotIn('6,00%',r['answer'])
 def test_zero_relative_strength_is_valid(self):
  p=payload();p['monitor'].update(vn30_return_5d=5,relative_strength_vn30=0);r=self.ask('So với VN30?',p);self.assertIn('ngang VN30 0,00',r['answer'])
 def test_followup_inherits_two_sessions_not_default_five(self):
  first=self.ask('So với VNINDEX trong 2 phiên?');last=self.ask('Còn so với VN30 thì sao?',state=first['state']);self.assertEqual(last['evidence']['relative']['required_sessions'],2);self.assertEqual(last['evidence']['relative']['start_date'],'2026-11-27')
 def test_new_independent_question_defaults_to_five(self):
  first=self.ask('So với VNINDEX trong 2 phiên?');last=self.ask('So với VN30?',state=first['state']);self.assertEqual(last['evidence']['relative']['required_sessions'],5)
 def test_unsupported_explicit_period_not_silently_five(self):
  r=self.ask('So với VN30 trong 1 tháng?');self.assertIn('không tự thay bằng 5 phiên',r['answer'])
 def test_combined_question_no_model_required(self):
  r=self.ask('RSI của PVD bao nhiêu và 5 phiên qua có vượt VN30 không?');self.assertFalse(r['open']);self.assertIn('55,00',r['answer']);self.assertIn('kém VN30',r['answer'])

 def test_spoken_session_counts(self):
  from agent.market_lookup import plan
  for text,n in [('năm',5),('mười hai',12),('hai mươi lăm',25),('hai trăm bốn mươi',240)]:self.assertEqual(plan('So với VN30 trong '+text+' phiên?',{})['period']['n'],n)
 def test_natural_price_with_ticker(self):
  self.assertIn('105,00',self.ask('Giá PVD thế nào?')['answer'])
 def test_indicator_change_does_not_add_unasked_price(self):
  r=self.ask('RSI tăng bao nhiêu?');self.assertIn('tăng 1,00',r['answer']);self.assertNotIn('Giá đóng cửa',r['answer'])
 def test_previous_indicator_not_compared_across_changed_series(self):
  p=payload();p['lookup_data']['chart'][-1]['rsi']=90;r=self.ask('RSI tăng hay giảm?',p);self.assertIn('55,00',r['answer']);self.assertIn('thiếu mốc',r['answer'])

class MarketEndpointTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'qa.sqlite'),'AI_STOCK_MANAGED_RUN':'0','EOD_ENABLED':'false','NEWS_SCHEDULER_ENABLED':'false'});self.env.start();initialize();self.data=payload()
  with connection() as c:
   from agent.analysis_chat import tables
   tables(c);c.execute('INSERT INTO analysis_chat_contexts VALUES(?,?,?,?,?)',('frozen','old-job','PVD',encode(self.data),'2026-12-01'))
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def ask(self,message):return ask_analysis(dict(analysis_context_id='frozen',message=message))
 def test_direct_offline_has_zero_gateway_and_model_calls(self):
  with patch('agent.analysis_chat.get_client',side_effect=AssertionError('model forbidden')),patch('services.market_data_service.get_market_data_service',side_effect=AssertionError('FHSC forbidden')),patch('services.analysis_service.get_analysis_bundle',side_effect=AssertionError('analysis forbidden')):
   for q in ('RSI đang thế nào?','Giá mã này thế nào?','Trong 5 phiên so với VNINDEX và VN30?','RSI của PVD bao nhiêu và 5 phiên có vượt VN30 không?'):
    r,status=self.ask(q);self.assertEqual(status,200);self.assertEqual(r['method'],'lookup');self.assertEqual(r['context']['job_id'],'old-job')
 def test_missing_model_does_not_remove_verified_numeric_parts(self):
  with patch('agent.analysis_chat.get_client',side_effect=OllamaConnectionError('off')):r,status=self.ask('Giải thích RSI đang thế nào?')
  self.assertEqual(status,200);self.assertIn('55,00',r['answer']);self.assertTrue(r['explanation_unavailable'])
 def test_mismatch_recognized_even_lowercase(self):
  with connection() as c:c.execute("INSERT INTO analysis_jobs(id,cache_key,symbol,params_json,state,created_at) VALUES('acb-old','a','ACB','{}','complete','2026-12-01')")
  r,status=self.ask('RSI của acb bao nhiêu?');self.assertEqual(status,200);self.assertIn('khác mã đang xem',r['answer']);self.assertIn('acb-old',r['sources'][0]['url']);self.assertNotIn('55,00',r['answer'])
 def test_old_snapshot_does_not_refresh_values(self):
  with patch('database.get_daily_prices_as_of',side_effect=AssertionError('must use frozen snapshot')):r,status=self.ask('RSI hiện tại hôm nay bao nhiêu?')
  self.assertTrue(r['answer'].startswith('Theo bản phân tích phiên 2026-12-01'));self.assertIn('55,00',r['answer'])
