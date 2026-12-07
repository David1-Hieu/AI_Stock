import unittest,tempfile,os,copy,threading,time
from pathlib import Path
from unittest.mock import patch
from database import init_db,upsert_daily_prices,upsert_technical_snapshot,upsert_holding,save_recommendation,add_watchlist
from services.analysis_jobs import initialize,connection,encode
from services.chat_conversations import create,submit,read
from services.chat_data import load_stock
from agent.global_chat import resolve
from tests.test_market_chat import payload,DATES

class GlobalChatTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'qa.sqlite'),'AI_STOCK_MANAGED_RUN':'0','EOD_ENABLED':'false','NEWS_SCHEDULER_ENABLED':'false'});self.env.start();init_db();initialize();self.key=create()
  self.prices=[]
  for code,step in [('PVD',1),('HPG',.5),('VNINDEX',.6),('VN30',1.2)]:
   self.prices += [dict(symbol=code,trade_date=d,close=100+i*step,open=110,source='fhsc',price_unit='vnd' if code not in ('VNINDEX','VN30') else 'point',adjustment_basis='provider_default:fhsc',session_status='provider_closed') for i,d in enumerate(DATES)]
  upsert_daily_prices(self.prices)
  upsert_technical_snapshot(dict(symbol='PVD',trade_date=DATES[-2],rsi=0,macd=0,technical_score=30))
  upsert_technical_snapshot(dict(symbol='HPG',trade_date=DATES[-1],rsi=65,technical_score=25))
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def ask(self,q,view=None):
  r,s=submit(self.key,{'message':q,'view':view or {}});self.assertEqual(s,200);return r['response']
 def test_year_mode_follows_symbol_across_another_pages_quarter_view(self):
  self.ask('EPS P/E theo năm 2025 của PVD?')
  self.ask('Còn HPG?',{'valuation_mode':'quarter'})
  self.assertEqual(read(self.key)['state']['valuation_mode'],'year');self.assertEqual(read(self.key)['state']['symbol'],'HPG')
 def test_combined_indicator_and_valuation_keeps_both(self):
  from agent.analysis_chat import tables
  p=payload();p['fundamental']={'ratios':[{'year':2025,'pe':0,'pb':1,'eps':100,'source':'fhsc'}]}
  with connection() as c:tables(c);c.execute('INSERT INTO analysis_chat_contexts VALUES(?,?,?,?,?)',('combo','old-job','PVD',encode(p),'2026-12-01'))
  r=self.ask('RSI và EPS P/E theo năm 2025?',{'analysis_context_id':'combo'});self.assertIn('55,00',r['answer']);self.assertIn('P/E 0,00',r['answer']);self.assertIn('EPS 100',r['answer'])
 def test_latest_metric_has_own_date_zero_valid(self):
  r=self.ask('Giá và RSI PVD mới nhất?');self.assertIn('105,00',r['answer']);self.assertIn('0,00',r['answer']);self.assertIn('30/11/2026',r['answer']);self.assertIn('01/12/2026',r['answer']);self.assertEqual(r['evidence']['indicators']['rsi']['date'],DATES[-2])
 def test_override_page_and_followup(self):
  with patch('agent.global_chat.saved_context',return_value={**payload(),'symbol':'ACB'}):r=self.ask('RSI PVD bao nhiêu?',{'analysis_context_id':'acb'})
  self.assertEqual(r['context']['symbol'],'PVD')
  r=self.ask('RSI mã này bao nhiêu?',{'symbol':'HPG'});self.assertEqual(r['context']['symbol'],'HPG')
  self.ask('PVD có vượt VN30 trong 2 phiên không?');r=self.ask('Còn HPG?');self.assertIn('Trong 2 phiên',r['answer']);self.assertIn('HPG',r['answer']);self.assertIn('VN30',r['answer'])
 def test_pinned_snapshot_survives_navigation_and_repeated_follow(self):
  from agent.analysis_chat import tables
  p=payload()
  with connection() as c:tables(c);c.execute('INSERT INTO analysis_chat_contexts VALUES(?,?,?,?,?)',('frozen','old-job','PVD',encode(p),'2026-12-01'))
  self.assertIn('55,00',self.ask('RSI phiên này?',{'analysis_context_id':'frozen'})['answer'])
  self.ask('Còn VN30?');r=self.ask('Vậy RSI?');self.assertIn('55,00',r['answer']);self.assertEqual(read(self.key)['state']['analysis_context_id'],'frozen')
  r=self.ask('RSI mới nhất đã lưu?');self.assertIn('0,00',r['answer'])
 def test_historical_cutoff_does_not_use_future_price(self):
  r=self.ask('Giá PVD ngày 27/11/2026?');self.assertIn('103,00',r['answer']);self.assertNotIn('105,00',r['answer']);self.assertFalse(any(a.get('kind')=='analyze' for a in r['actions']))
 def test_missing_metric_offers_analysis_without_calling_source(self):
  with patch('services.analysis_jobs.register',side_effect=AssertionError('no analysis')):r=self.ask('RSI ACB bao nhiêu?')
  self.assertTrue(any(a.get('kind')=='analyze' for a in r['actions']))
 def test_comparison_aligns_endpoints_and_partial_code(self):
  r=self.ask('So sánh PVD và HPG trong 5 phiên so với VNINDEX');self.assertEqual(r['coverage']['eligible'],2);self.assertEqual(r['evidence']['start'],DATES[0])
  r=self.ask('So sánh PVD và ACB trong 5 phiên so với VNINDEX');self.assertEqual(r['coverage'],{'eligible':1,'total':2})
  with connection() as c:c.execute("DELETE FROM daily_prices WHERE symbol='VN30'")
  r=self.ask('So sánh PVD và HPG trong 5 phiên so với VNINDEX và VN30');self.assertEqual(r['coverage']['eligible'],2);self.assertIsNotNone(r['evidence']['series'][0]['window']['relative_strength_vnindex']);self.assertIsNone(r['evidence']['series'][0]['window']['relative_strength_vn30'])
 def test_comparison_unsupported_window_not_silently_five(self):
  self.assertIn('không tự thay',self.ask('So sánh PVD và HPG trong 1 tháng so với VN30')['answer'])
 def test_rankings_use_distinct_metrics(self):
  upsert_holding('PVD',1,200);upsert_holding('HPG',100,103)
  extra=[dict(symbol=s,trade_date='2026-12-02',close=v,source='fhsc',price_unit='vnd',adjustment_basis='provider_default:fhsc',session_status='provider_closed') for s,v in [('PVD',100),('HPG',102)]];upsert_daily_prices(extra)
  r=self.ask('Trong danh mục mã nào giảm mạnh nhất phiên gần nhất?');self.assertTrue(r['answer'].startswith('Phiên 2026-12-02: PVD'));self.assertEqual(r['coverage']['eligible'],2)
  r=self.ask('Vị thế nào đang lỗ nhiều tiền nhất?');self.assertTrue(r['answer'].startswith('HPG'));self.assertEqual(r['evidence']['metric'],'unrealized_pl_vnd')
  r=self.ask('Còn lỗ bao nhiêu phần trăm?');self.assertEqual(r['evidence']['metric'],'position_return_percent')
 def test_empty_and_no_losses(self):
  self.assertIn('trống',self.ask('Vị thế nào lỗ nhiều tiền nhất?')['answer']);upsert_holding('PVD',10,1);self.assertIn('đều không lỗ',self.ask('Vị thế nào lỗ nhiều tiền nhất?')['answer'])
 def test_recent_signal_uses_session_not_creation(self):
  add_watchlist('PVD');save_recommendation(dict(symbol='PVD',analysis_date=DATES[-2],success=True,system_action='WATCH',signals=[]))
  r=self.ask('Mã nào trong danh sách theo dõi có tín hiệu mới?');self.assertEqual(r['evidence']['rows'][0]['date'],DATES[-2]);self.assertEqual(r['evidence']['rows'][0]['status'],'Theo dõi')
 def test_idempotency_persistent_history(self):
  body={'message':'RSI PVD?','request_key':'same'};a,_=submit(self.key,body);b,_=submit(self.key,body);self.assertEqual(a['turn_id'],b['turn_id']);self.assertEqual(len(read(self.key)['turns']),1)
 def test_explicit_analysis_action_reuses_running_job(self):
  from app import create_app
  from unittest.mock import Mock
  app=create_app();client=app.test_client()
  with patch('services.analysis_jobs.start_worker',return_value=Mock()),patch('services.runtime_checks.stock_runtime_error',return_value=None):
   first=client.post('/api/chat/conversations/'+self.key+'/analyze',json={'symbol':'PVD'});second=client.post('/api/chat/conversations/'+self.key+'/analyze',json={'symbol':'PVD'})
  self.assertEqual(first.status_code,202);self.assertEqual(first.json['job_id'],second.json['job_id']);self.assertFalse(second.json['created']);self.assertEqual(len(read(self.key)['analysis_jobs']),1)
 def test_bad_context_is_400(self):
  self.assertEqual(submit(self.key,{'message':'x','view':[]})[1],200) # empty list normalized to empty context
  self.assertEqual(submit(self.key,{'message':'x','view':['bad']})[1],400)
 def test_direct_queries_offline_no_generation_or_provider(self):
  with patch('agent.ollama_client.get_client',side_effect=AssertionError('Ollama forbidden')),patch('services.market_data_service.get_market_data_service',side_effect=AssertionError('FHSC forbidden')):
   for q in ['RSI PVD?','PVD so với VN30?','Vị thế nào lỗ nhiều tiền nhất?','So sánh PVD và HPG trong 5 phiên so với VNINDEX','Gần đây HPG có tin gì?']:
    r=self.ask(q);self.assertTrue(all(v==0 for v in r['usage'].values()))
 def test_roman_quarter_is_not_a_symbol(self):
  from agent.global_chat import symbols_in
  self.assertEqual(symbols_in('Con số này là riêng quý III hay lũy kế?'),[])
 def test_ordinal_news_selection_uses_exact_id(self):
  with patch('agent.global_chat.news_search',return_value={'answer':'news','news':[{'article_id':11,'title':'one'},{'article_id':22,'title':'two'}]}):self.ask('Gần đây HPG có tin gì?')
  state=read(self.key)['state'];r,state=resolve('Tóm tắt bài thứ hai',state,{});self.assertEqual(r['body']['article_id'],22);self.assertEqual(state['article_title'],'two')
 def test_inflight_finance_returns_known_price_and_loading(self):
  from agent.analysis_chat import tables
  p=payload();p['financial_state']='running'
  with connection() as c:tables(c);c.execute('INSERT INTO analysis_chat_contexts VALUES(?,?,?,?,?)',('partial','old-job','PVD',encode(p),'2026-12-01'))
  r=self.ask('P/E EPS theo quý?',{'analysis_context_id':'partial'});self.assertIn('đang tải',r['answer'])
 def test_turn_audit_excludes_other_thread(self):
  from services.chat_audit import audit,count
  with audit() as usage:
   count('https://api.fhsc.com.vn/data');thread=threading.Thread(target=lambda:count('https://api.fhsc.com.vn/scheduler'));thread.start();thread.join();count('http://localhost:11434/api/chat')
  self.assertEqual(usage['fhsc_http'],1);self.assertEqual(usage['ollama_generation'],1)
 def test_busy_article_retry_keeps_original_article_id(self):
  with patch('services.chat_conversations.resolve',return_value=({'deferred':'article','body':{'article_id':11,'action':'summary'}},{})),patch('agent.article_chat.ask_article',return_value=({'busy':True},202)):
   r,_=submit(self.key,{'message':'Tóm tắt bài thứ hai'})
   for _ in range(80):
    t=read(self.key)['turns'][-1]
    if t['status']!='running':break
    time.sleep(.02)
   self.assertEqual(t['response']['retry_action']['article_id'],11);self.assertTrue(t['response']['retryable'])
 def test_saved_reconstructed_monitor_score_is_reused_only_for_matching_window(self):
  p=payload();p['monitor'].update(technical_score_start=0,technical_score_end=0,technical_score_change=0,technical_version='technical-v1')
  with connection() as c:c.execute('INSERT INTO analysis_jobs(id,cache_key,symbol,params_json,state,created_at,result_json) VALUES(?,?,?,?,?,?,?)',('monitor','mon','PVD','{}','complete','2026-12-01',encode(p)))
  self.assertEqual(load_stock('PVD')['monitor']['technical_score_change'],0)
  with connection() as c:p['monitor']['start_date']='2026-11-20';c.execute('UPDATE analysis_jobs SET result_json=?',(encode(p),))
  self.assertIsNone(load_stock('PVD')['monitor']['technical_score_change'])
 def test_latest_eod_uses_matching_denominators_annual_unchanged(self):
  p=payload();p['fundamental']={'ratios':[{'year':2025,'pe':15.17,'pb':.94,'eps':1868}],'quarterly_valuation_ratios':[{'period':'2026-Q3','display_valuation':{'eps_ttm':{'value':100,'value_decimal':'100','kind':'estimated'},'bvps':{'value_decimal':'200'},'price':{'date':'2026-11-30'},'pe':{'value':1},'pb':{'value':.5}}}]}
  with connection() as c:
   c.execute('INSERT INTO analysis_jobs(id,cache_key,symbol,params_json,state,created_at,result_json,finished_at) VALUES(?,?,?,?,?,?,?,?)',('saved','key','PVD','{}','complete','2026-12-01',encode(p),'2026-12-01'))
   c.execute('CREATE TABLE exchange_eod_jobs(symbol TEXT,session_date TEXT,state TEXT,metrics_json TEXT)')
   c.execute('INSERT INTO exchange_eod_jobs VALUES(?,?,?,?)',('PVD','2026-12-01','complete',encode({'display_valuation':{'period':'2026-Q3','price_date':'2026-12-01','price_vnd':'105','price_source':'fhsc','eps_ttm':'100','bvps':'200','pe':1.05,'pb':.525}})))
  f=load_stock('PVD')['fundamental'];self.assertEqual(f['ratios'],p['fundamental']['ratios']);self.assertEqual(f['quarterly_valuation_ratios'][0]['display_valuation']['pe']['value'],1.05)
  with connection() as c:c.execute("UPDATE exchange_eod_jobs SET metrics_json=?",(encode({'display_valuation':{'period':'2026-Q3','price_date':'2026-12-01','eps_ttm':'99','bvps':'200','pe':123}}),))
  self.assertEqual(load_stock('PVD')['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']['pe']['value'],1)
 def test_late_answers_remain_attached_to_original_turn(self):
  entered=threading.Event();release=threading.Event()
  def ask(body):
   if body['article_id']==1:entered.set();release.wait(5)
   return {'success':True,'answer':'article '+str(body['article_id'])},200
  with patch('services.chat_conversations.resolve',side_effect=lambda m,s,v,a:({'deferred':'article','body':{'article_id':a['article_id'],'action':'ask'}},s)),patch('agent.article_chat.ask_article',side_effect=ask):
   a,_=submit(self.key,{'message':'one','action':{'article_id':1}});self.assertTrue(entered.wait(2));b,_=submit(self.key,{'message':'two','action':{'article_id':2}})
   for _ in range(60):
    turns=read(self.key)['turns']
    if len(turns)==2 and turns[1]['status']=='complete':break
    time.sleep(.03)
   self.assertEqual(turns[0]['status'],'running');self.assertEqual(turns[1]['response']['answer'],'article 2');release.set()
   for _ in range(80):
    turns=read(self.key)['turns']
    if turns[0]['status']=='complete':break
    time.sleep(.03)
   self.assertEqual(turns[0]['response']['answer'],'article 1')
if __name__=='__main__':unittest.main()
