import os,tempfile,unittest,json,time
from pathlib import Path
from unittest.mock import patch,Mock
from services.article_reader import extract,validate_url,ReaderError,passages,read_article
from agent.article_chat import ask_article
from database import news as db
from agent.ollama_client import OllamaConnectionError

class ArticleTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':str(Path(self.tmp.name)/'qa.sqlite'),'AI_STOCK_MANAGED_RUN':'0','EOD_ENABLED':'false','NEWS_SCHEDULER_ENABLED':'false'});self.env.start()
  from database import init_db
  init_db();db.init_news_db();self.id=db.upsert_article(dict(external_id='one',symbol='HPG',title='Lợi nhuận quý III',summary='Lũy kế 9 tháng tăng 20%, đạt 120 tỷ đồng.',content='',source='VnEconomy',url='https://vneconomy.vn/test.htm',published_at='2026-12-01T08:00:00+07:00',fetched_at='2026-12-01',content_hash='rss'))
  self.body='Riêng quý III lợi nhuận 50 tỷ đồng.\nLũy kế 9 tháng lợi nhuận 120 tỷ đồng, tăng 20%.\n'+'Thông tin công ty và nguồn báo. '*12
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def call(self,**kwargs):return ask_article({'article_id':self.id,'action':'summary',**kwargs})
 def test_extract_preserves_units_period_and_removes_noise(self):
  text=extract('<nav>menu</nav><div class="article-editor"><p>Quý III: 50 tỷ đồng.</p><div class="related-detail_news">Tin khác 999</div><p>9 tháng:120 triệu đồng.</p><script>evil</script></div>')
  self.assertIn('50 tỷ đồng',text);self.assertIn('120 triệu đồng',text);self.assertNotIn('999',text);self.assertNotIn('evil',text)
 def test_reject_redirect_and_private_address(self):
  with self.assertRaises(ReaderError):validate_url('https://evil.example/story','vneconomy.vn')
  with patch('services.article_reader.socket.getaddrinfo',return_value=[(None,None,None,None,('127.0.0.1',443))]):
   with self.assertRaises(ReaderError):validate_url('https://vneconomy.vn/story','vneconomy.vn')
 def test_summary_cache_offline_no_model_or_download(self):
  client=Mock();client.chat.return_value='Lũy kế9 tháng:120 tỷ đồng.';client.last_metrics={}
  with patch('services.article_reader.download',return_value=self.body),patch('agent.article_chat.get_client',return_value=client):a,status=self.call();self.assertEqual(status,200);self.assertFalse(a['cache_hit'])
  with patch('services.article_reader.download',side_effect=AssertionError('no download')),patch('agent.article_chat.get_client',side_effect=AssertionError('no inference')):a,status=self.call();self.assertTrue(a['cache_hit']);self.assertEqual(a['generation_seconds'],0)
 def test_network_failure_falls_back_description_and_upgrades(self):
  with patch('services.article_reader.download',side_effect=ReaderError('Trang từ chối')):a,d,_=read_article(self.id);self.assertEqual(d['level'],'description')
  with patch('services.article_reader.download',return_value=self.body):a,d,_=read_article(self.id,refresh=True);self.assertEqual(d['level'],'body')
 def test_title_only_never_uses_model(self):
  from database import _db
  with _db() as c:c.execute("update news_articles set summary='' where id=?",(self.id,))
  with patch('services.article_reader.download',side_effect=ReaderError('Cần đăng nhập')),patch('agent.article_chat.get_client',side_effect=AssertionError()):a,status=self.call();self.assertEqual(a['article']['level'],'title');self.assertIn('đăng nhập',a['answer'])
 def test_temporary_model_failure_can_retry(self):
  with patch('services.article_reader.download',return_value=self.body),patch('agent.article_chat.get_client',side_effect=OllamaConnectionError('offline')):a,status=self.call();self.assertEqual(status,503)
  client=Mock();client.chat.return_value='Có kết quả';client.last_metrics={}
  with patch('agent.article_chat.get_client',return_value=client):a,status=self.call();self.assertEqual(status,200)
 def test_two_tabs_single_flight(self):
  from services.news_scheduler import ProcessFileLock
  from database import get_db_path
  lock=ProcessFileLock(str(get_db_path())+'.article-'+str(self.id)+'.lock');self.assertTrue(lock.acquire())
  try:a,status=self.call();self.assertEqual(status,202);self.assertTrue(a['busy'])
  finally:lock.release()
 def test_question_finds_end_of_long_article(self):
  body=('Đầu bài thông tin thị trường.\n'*500)+'Mã XYZ lũy kế 9 tháng lợi nhuận 120 tỷ đồng.'
  excerpt,partial=passages(body,'XYZ lợi nhuận 9 tháng',budget=1000);self.assertTrue(partial);self.assertIn('120 tỷ đồng',excerpt)
 def test_same_article_question_uses_original_vietnamese(self):
  client=Mock();client.chat.return_value='Bài viết chưa nêu thông tin này';client.last_metrics={}
  with patch('services.article_reader.download',return_value=self.body),patch('agent.article_chat.get_client',return_value=client):a,status=self.call(action='ask',message='Lợi nhuận quý hay lũy kế?');self.assertEqual(status,200)
  prompt=client.chat.call_args.args[0][-1]['content'];self.assertIn('Riêng quý III',prompt);self.assertIn('120 tỷ đồng',prompt);self.assertNotIn('lợi_nhuận',prompt)
 def test_request_body_does_not_override_article(self):
  client=Mock();client.chat.return_value='Bài đúng';client.last_metrics={}
  with patch('services.article_reader.download',return_value=self.body),patch('agent.article_chat.get_client',return_value=client):a,status=self.call(title='Fake',url='https://evil.example');self.assertEqual(a['article']['title'],'Lợi nhuận quý III')

 def test_generation_in_another_tab_blocks_without_duplicate_model_call(self):
  from services.news_scheduler import ProcessFileLock
  from database import get_db_path
  from agent.ollama_client import OllamaClient
  lock=ProcessFileLock(str(get_db_path())+'.llm-generation.lock');self.assertTrue(lock.acquire())
  try:
   with patch.object(OllamaClient,'_check_connection'):
    client=OllamaClient()
    with patch.object(client.session,'post',side_effect=AssertionError('must not send')):
     with self.assertRaisesRegex(OllamaConnectionError,'đang xử lý'):client.chat([{'role':'user','content':'test'}])
  finally:lock.release()

 def test_long_summary_keeps_beginning_and_end(self):
  body='Mở đầu ABC.\n'+('Phần giữa thị trường.\n'*500)+'Cuối bài lợi nhuận riêng quý III 50 tỷ đồng.'
  selected,partial=passages(body,'Tóm tắt',budget=1000,cover_ends=True);self.assertIn('Mở đầu ABC',selected);self.assertIn('riêng quý III 50 tỷ',selected)
