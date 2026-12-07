import os,sys,json,time,copy,tempfile,threading,sqlite3,hashlib
from pathlib import Path
from unittest.mock import patch,Mock
from datetime import datetime
import pandas as pd
ROOT=Path('D:\\Graduate project\\Graduate project');sys.path.insert(0,str(ROOT));os.chdir(ROOT);OUT=ROOT/'docs/verification/system-audit/fixes-20261203';os.environ.update(STOCK_ANALYZE_DB=str(OUT/'flows-final5.sqlite'),EOD_CATCHUP_DAYS='1',EOD_RETRY_SECONDS='60',AI_STOCK_MANAGED_RUN='0',NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='true')
from app import create_app
from services import analysis_jobs as jobs
from database import init_db,upsert_daily_prices,upsert_technical_snapshot,save_recommendation,use_database,add_watchlist,upsert_holding,news as newsdb
from tests.test_market_chat import DATES
app=create_app();client=app.test_client();cases=[]
def case(code,group,operation,expected,kind,fn):
 try:value=fn();status='Đạt'
 except Exception as exc:value={'exception':type(exc).__name__,'detail':str(exc)};status='Lỗi'
 path='api/'+code+'.json';OUT.joinpath(path).write_text(jobs.encode(value),encoding='utf-8');cases.append({'id':code,'group':group,'operation':operation,'expected':expected,'observed':value.get('summary',str(value)[:250]) if isinstance(value,dict) else str(value)[:250],'status':status,'kind':kind,'proof':path});OUT.joinpath('api/flow-cases.json').write_text(jobs.encode(cases),encoding='utf-8');print(code,status,flush=True);return value
hpg=json.loads((OUT/'api/hpg-live-job.json').read_text(encoding='utf-8'))['result'];pvd=json.loads((OUT/'api/pvd-historical-replay.json').read_text(encoding='utf-8'))
# Normal API creates/edits survive a new Flask application, isolated SQLite.
def positions():
 r=client.post('/api/portfolio',json={'symbol':'HPG','quantity':10,'avg_cost':20});assert r.status_code in (200,201)
 r=client.post('/api/portfolio',json={'symbol':'HPG','quantity':25,'avg_cost':19});assert r.status_code in (200,201)
 p=create_app().test_client().get('/api/portfolio').json;row=next(x for x in p['data'] if x['symbol']=='HPG');assert row['quantity']==25 and row['avg_cost']==19
 return {'summary':'Thêm/sửa 25 cp, giá vốn19, đọc lại bằng Flask app mới còn nguyên','response':p}
case('P01','Danh mục','Thêm vị thế rồi sửa số lượng/giá vốn; tạo app mới đọc lại','Giữ đúng dữ liệu qua vòng đời ứng dụng','API thật, DB QA',positions)
def position_error():
 r=client.post('/api/portfolio',json={'symbol':'HPG','quantity':'không phải số','avg_cost':20});assert r.status_code==400;assert client.delete('/api/portfolio/HPG').status_code==200;assert client.get('/api/portfolio').json['data']==[]
 return {'summary':'Số lượng sai bị400, xóa vị thế về danh mục trống','invalid_status':r.status_code,'response':r.json}
case('P02','Danh mục','Nhập số lượng sai; xóa vị thế','400 và danh mục trống hợp lệ','API thật, DB QA',position_error)
def watchcrud():
 r=client.post('/api/watchlist',json={'symbol':'SHS'});assert r.status_code==201;assert any(x['symbol']=='SHS' for x in create_app().test_client().get('/api/watchlist').json['data']);assert client.delete('/api/watchlist/SHS').status_code==200
 return {'summary':'Thêm/đọc lại/xóa SHS; bootstrap queued, không lấy giá trong request','response':r.json}
case('W01','Theo dõi','Thêm SHS; đọc lại; xóa','Mã đúng, tác vụ cập nhật đăng ký ở backend','API thật, DB QA',watchcrud)
# Real screener route/ranking with captured per-symbol analysis; output paths are QA-only.
import services.screener_service as sc
from batch_collect import make_stock_row
screen_dir=OUT/'screener';screen_dir.mkdir(exist_ok=True)
def collect(symbol,**kw):
 if symbol=='ZZZ':raise TimeoutError('Nguồn mô phỏng chưa trả dữ liệu')
 b=copy.deepcopy(hpg if symbol=='HPG' else pvd);return make_stock_row(symbol,b['technical'],b['fundamental'])
screen_patches=[patch.object(sc,'BATCH_RESULTS_DIR',screen_dir),patch.object(sc,'CACHE_DIR',screen_dir/'cache'),patch.object(sc,'WEB_RESULT_PATH',screen_dir/'latest.json'),patch.object(sc,'collect_one_symbol',side_effect=collect),patch.object(sc,'_enrich_relative_strength',return_value={'version':'audit-no-benchmark','benchmark':'VNINDEX','coverage_count':0,'errors':[]})]
for p in screen_patches:p.start()
def screening():
 r=client.post('/api/screener/run',json={'symbols':'HPG,PVD,ZZZ'});assert r.status_code==200;b=r.json;assert b['data_status']=='partial';assert len(b['data'])==3;row=next(x for x in b['data'] if x['symbol']=='HPG');assert row['final_score']==hpg['scoring']['final_score'];assert next(x for x in b['data'] if x['symbol']=='ZZZ')['last_price'] is None
 OUT.joinpath('fixtures/screener-partial.json').write_text(jobs.encode(b),encoding='utf-8');return {'summary':'2 mã hợp lệ giữ kết quả, ZZZ thiếu; điểm HPG bằng endpoint cùng kỳ','status':r.status_code,'body':b,'analysis_hpg_score':hpg['scoring']['final_score']}
case('S01','Bộ lọc','Chạy HPG/PVD/ZZZ qua route thật','Bảng từng phần; không đổi điểm giữa bộ lọc/phân tích','Payload nguồn phát lại, route/scorer thật',screening)
def screen_fail():
 old=(screen_dir/'latest.json').read_bytes()
 with patch.object(sc,'collect_one_symbol',side_effect=TimeoutError('Nguồn mô phỏng tạm dừng')):r=client.post('/api/screener/run',json={'symbols':'HPG,PVD'})
 assert r.json['data_status']=='unavailable';assert (screen_dir/'latest.json').read_bytes()==old;invalid=client.post('/api/screener/run',json={'symbols':'!@#'});assert invalid.status_code==400
 return {'summary':'Nguồn lỗi toàn bộ giữ file kết quả tốt, mã sai trả400','unavailable':r.json,'invalid_status':invalid.status_code}
case('S02','Bộ lọc','Tất cả nguồn lỗi; nhập mã sai','Giữ kết quả cũ; không giả bảng rỗng thành thành công','Lỗi nguồn mô phỏng',screen_fail)
for p in reversed(screen_patches):p.stop()
# Worker controlled failure then success, no source HTTP.
def retry_worker():
 release=threading.Event();validation=[];tech=[];full=[]
 def valid(s):
  validation.append(s)
  return {'valid':False,'reason':'REFERENCE_UNAVAILABLE','message':'Chưa kết nối được nguồn để kiểm tra mã.'} if len(validation)==1 else {'valid':True,'symbol':s}
 def build(s,chart_days=90):tech.append(s);return copy.deepcopy(hpg['technical']),copy.deepcopy(hpg['chart'])
 def finish(s,chart_days=90,technical_bundle=None):full.append(s);release.wait(5);return copy.deepcopy(hpg)
 try:
  with patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=valid),patch('services.analysis_service.build_technical_bundle',side_effect=build),patch('services.analysis_service.get_analysis_bundle',side_effect=finish),patch('services.analysis_snapshot_service.persist_analysis_bundle',return_value={}):
   first=client.post('/api/analysis-jobs',json={'symbol':'HPG','refresh':True}).json['job']['id']
   def wait(job,states):
    for _ in range(200):
     v=client.get('/api/analysis-jobs/'+job).json
     if v['job']['state'] in states:return v
     time.sleep(.03)
    raise AssertionError('job timeout')
   failed=wait(first,{'failed'});assert failed['job']['errors']['reason']=='REFERENCE_UNAVAILABLE';retry=client.post('/api/analysis-jobs',json={'symbol':'HPG'}).json['job']['id'];duplicate=client.post('/api/analysis-jobs',json={'symbol':'HPG'}).json['job']['id'];assert retry!=first and retry==duplicate
   for _ in range(100):
    v=client.get('/api/analysis-jobs/'+retry).json
    if v['job']['technical_state']=='complete':break
    time.sleep(.03)
   assert v['job']['technical_state']=='complete';release.set();good=wait(retry,{'complete'});assert validation==['HPG','HPG'];assert tech==['HPG'] and full==['HPG']
   return {'summary':'Retry có ID mới, bấm trùng cùng ID; hồ sơ gọi2 lần, kỹ thuật/cơ bản1 lần','failed':failed['job'],'retry':good['job'],'validation_calls':validation,'technical_calls':tech,'financial_calls':full}
 finally:release.set();jobs.stop_workers()
case('A02','Phân tích','Nguồn lỗi xác thực lần đầu; Thử lại; hai lần bấm nhanh','Lượt mới vượt xác thực, job đang chạy được dùng chung','Nguồn mô phỏng, worker/API thật',retry_worker)
# OHLCV/points/recommendation semantics.
prices=[]
for code,step,unit in [('PVD',1,'vnd'),('VNINDEX',.6,'point')]:
 prices += [dict(symbol=code,trade_date=d,close=100+i*step,open=110,volume=1000,source='audit_fixture',price_unit=unit,adjustment_basis='audit_same_basis',session_status='provider_closed') for i,d in enumerate(DATES)]
upsert_daily_prices(prices)
def monitor_normal():
 r=client.get('/api/monitor/PVD/5d').json;m=r.get('data',r);assert abs(m['average_close_5d']-103)<1e-9;assert abs(m['return_5d']-5)<1e-8;assert abs(m['relative_strength_vnindex']-2)<1e-8;assert m.get('relative_strength_vn30') is None
 return {'summary':'TB103; lợi suất5%; RS VNINDEX2 điểm%; VN30 thiếu giữ null','body':r}
case('M01','Theo dõi 5 phiên','Đọc 6 giá chốt với chỉ số cùng hai ngày','TB5, biến động6 giá, RS đúng; thiếu VN30 không mất VNINDEX','OHLCV mô phỏng',monitor_normal)
def monitor_edges():
 for day in (DATES[0],DATES[-1]):upsert_technical_snapshot({'symbol':'PVD','trade_date':day,'technical_score':0,'technical_version':'technical-v1'})
 r=client.get('/api/monitor/PVD/5d').json;m=r.get('data',r);assert m['technical_score_change']==0
 with jobs.connection() as c:c.execute('DELETE FROM technical_snapshots WHERE symbol=? AND trade_date=?',('PVD',DATES[0]))
 r2=client.get('/api/monitor/PVD/5d').json;m2=r2.get('data',r2);assert m2['technical_score_change'] is None;assert m2['missing'].get('technical_start')
 return {'summary':'Thay đổi0 điểm hợp lệ; thiếu mốc đầu trảnull kèm ngày thiếu','zero':r,'missing_start':r2}
case('M02','Theo dõi 5 phiên','Hai điểm bằng0 rồi bỏ mốc đầu','0 là dữ liệu hợp lệ; thiếu lịch sử là null','Điểm/OHLCV mô phỏng',monitor_edges)
def midnight():
 save_recommendation({'symbol':'PVD','analysis_date':'2026-11-30','window_sessions':5,'success':True,'system_action':'WATCH','analyzed_at':'2026-12-01T03:01:00+07:00'})
 with jobs.connection() as c:c.execute("UPDATE recommendations SET created_at='2026-12-01T03:01:00+07:00' WHERE symbol='PVD'")
 from monitoring.five_day_analyzer import analyze_symbol
 m=analyze_symbol('PVD',analysis_date='2026-11-30');assert m['system_action']=='WATCH' and m['signal_status']=='complete'
 save_recommendation({'symbol':'PVD','analysis_date':DATES[-1],'success':True,'signals':[]});none=analyze_symbol('PVD');assert none['signal_status']=='no_trigger'
 OUT.joinpath('fixtures/recommendations-no-trigger.json').write_text(jobs.encode(client.get('/api/recommendations/latest').json),encoding='utf-8')
 save_recommendation({'symbol':'PVD','analysis_date':DATES[-1],'success':False,'system_action':'WAIT_FOR_DATA'});failed=analyze_symbol('PVD');assert failed['signal_status']=='incomplete'
 return {'summary':'Ngày dữ liệu30/11 khớp bản tạo01/12; không kích hoạt và lỗi là hai trạng thái','midnight':m,'no_trigger':none,'failed_rules':failed}
case('M03','Báo cáo & tín hiệu','Bản ghi sau nửa đêm; không kích hoạt; lỗi bộ quy tắc','Tra theo ngày dữ liệu và phân biệt ba trạng thái','Bản ghi QA mô phỏng',midnight)
# Scheduler, isolated database and explicit fake clock.
def clocks():
 from services.exchange_eod_scheduler import ExchangeEOD,connect,VN
 path=OUT/'scheduler-final5.sqlite';calendar={'source':'audit fake calendar','valid_from':'2026-12-01','valid_to':'2026-12-31','holidays':['2026-12-03']};calls=[]
 with use_database(path):
  init_db()
  for code in ['HPG','SHS','VGI','ZZZ']:add_watchlist(code)
  upsert_holding('HPG',1,10)
 def fetch(s):calls.append(s);f=pd.DataFrame([{'date':'2026-12-02','open':10,'high':11,'low':9,'close':10,'volume':100,'is_final':True}]);f.attrs.update(provider='audit_fixture',price_unit='thousand_vnd');return f
 resolve=lambda s:{'HPG':'HOSE','SHS':'HNX','VGI':'UPCOM'}.get(s);manager=ExchangeEOD(path,calendar=calendar,fetch=fetch,resolve=resolve);trace=[]
 for clock in ['14:44','14:45','14:59','15:00']:
  manager.tick(datetime.fromisoformat('2026-12-02T'+clock+':00').replace(tzinfo=VN));trace.append({'clock':clock,'calls':list(calls)})
 assert trace[0]['calls']==[] and trace[1]['calls']==['HPG'];assert 'SHS' not in trace[2]['calls'];assert calls.count('HPG')==2 and 'SHS' in calls and 'VGI' in calls
 count=len(calls);ExchangeEOD(path,calendar=calendar,fetch=fetch,resolve=resolve).tick(datetime(2026,12,2,15,1,tzinfo=VN));assert len(calls)==count
 manager.tick(datetime(2026,12,3,15,tzinfo=VN));assert len(calls)==count
 with connect(path) as c:rows=[dict(r) for r in c.execute('SELECT symbol,exchange,session_date,state,message FROM exchange_eod_jobs')]
 return {'summary':'14:45 HOSE;15:00 HNX/UPCOM và đối soát HOSE; union chống trùng; restart/nghỉ không gọi thêm','trace':trace,'rows':rows,'calendar':calendar}
case('E01','Scheduler','Chạy 14:44/14:45/14:59/15:00; restart và ngày nghỉ','Đúng sàn, một mã nhiều danh sách không tải trùng','Đồng hồ/lịch/nguồn mô phỏng',clocks)
def delayed():
 from services.exchange_eod_scheduler import ExchangeEOD,connect,VN
 path=OUT/'scheduler-delay-final5.sqlite';calls=[];old=[True]
 with use_database(path):init_db();add_watchlist('HPG')
 def fetch(s):
  calls.append(s);f=pd.DataFrame([{'date':'2026-12-01' if old[0] else '2026-12-02','open':10,'high':11,'low':9,'close':10,'volume':100,'is_final':True}]);f.attrs.update(provider='audit_fixture',price_unit='thousand_vnd');return f
 cal={'source':'audit verified calendar fixture','valid_from':'2026-12-01','valid_to':'2026-12-31','holidays':[]};m=ExchangeEOD(path,calendar=cal,fetch=fetch,resolve=lambda s:'HOSE');m.tick(datetime(2026,12,2,14,50,tzinfo=VN))
 with connect(path) as c:waiting=dict(c.execute("SELECT * FROM exchange_eod_jobs WHERE symbol='HPG' AND session_date='2026-12-02'").fetchone())
 assert waiting['state']=='waiting';old[0]=False;m.tick(datetime(2026,12,2,15,5,tzinfo=VN))
 with connect(path) as c:done=dict(c.execute("SELECT * FROM exchange_eod_jobs WHERE symbol='HPG' AND session_date='2026-12-02'").fetchone())
 assert done['state']=='complete'
 return {'summary':'Khởi động14:50 xử lý bùHOSE; nguồn phiên cũ chờ, phiên mới hoàn tất','waiting':waiting,'done':done,'calls':calls}
case('E02','Scheduler','Khởi động sau giờ; nguồn trả phiên cũ rồi trả phiên mới','Không gắn ngày mới cho giá cũ; thử lại có trạng thái','Đồng hồ/nguồn mô phỏng',delayed)
# News linking and graceful inference/provider errors.
class Provider:
 fail=False
 def status(self):return {'available':True,'provider':'audit_fixture','retryable':True}
 def fetch_latest(self,symbols):
  if self.fail:raise TimeoutError('audit simulated provider timeout')
  return [{'external_id':u,'url':u,'title':'HPG và PVD công bố báo cáo quý III','summary':'Hai doanh nghiệp công bố thông tin.','content':'','source':'CafeF','published_at':'2026-12-02T10:00:00+07:00'} for u in ['https://cafef.vn/audit-news.chn?utm_source=a','https://cafef.vn/audit-news.chn']]
class BrokenPredictor:
 def status(self):return {'available':True,'model_version':'audit-broken'}
 def predict(self,title):raise RuntimeError('audit simulated inference failure')
provider=Provider()
def rss():
 from services.portfolio_news_service import PortfolioNewsService
 newsdb.init_news_db();upsert_holding('HPG',1,20);upsert_holding('PVD',1,16);s=PortfolioNewsService(provider=provider,predictor=BrokenPredictor());first=s.refresh();second=s.refresh();feed=s.feed();rows=feed['data'];assert len(newsdb.articles(['HPG','PVD']))==2;assert len(rows)==1;assert set(rows[0]['related_symbols'])=={'PVD','HPG'};assert first.get('sentiment_errors',0)>0
 return {'summary':'Một URL chuẩn gắn2mã; cập nhật lại không sinh trùng; model lỗi vẫn hiện tin','first':first,'second':second,'feed':feed}
case('N02','RSS/PhoBERT','Một bài gắn HPG/PVD; URL tracking trùng; suy luận lỗi','Chống trùng URL, nhiều mã, tin vẫn hiển thị','RSS/model mô phỏng',rss)
def rss_failure():
 from services.portfolio_news_service import PortfolioNewsService
 provider.fail=True;s=PortfolioNewsService(provider=provider,predictor=BrokenPredictor());r=s.refresh();f=s.feed();assert r['available'] is False;assert len(f['data'])==1;return {'summary':'RSS timeout giữ một bài gắn hai mã đã lưu','refresh':r,'feed':f}
case('N03','RSS/PhoBERT','Nguồn RSS timeout sau khi đã có tin','Giữ tin và phân biệt lỗi nguồn','Nguồn mô phỏng',rss_failure)
# Only RSS description, actual article-chat interface with controlled model.
def description():
 from agent.article_chat import ask_article
 from services.article_reader import ReaderError
 aid=newsdb.upsert_article({'external_id':'audit-description','symbol':'HPG','title':'Báo cáo quý III','summary':'Lợi nhuận riêng quý III là 100 tỷ đồng.','source':'CafeF','url':'https://cafef.vn/audit-description.chn','published_at':'2026-12-02T10:00:00+07:00','content':'','fetched_at':'2026-12-03T21:00:00+07:00','content_hash':'audit'})
 model=Mock();model.last_metrics={};model.model='audit-qwen';model.chat.return_value='Theo mô tả RSS, 100 tỷ đồng thuộc riêng quý III. Chưa đọc được thân bài.'
 with patch('services.article_reader.download',side_effect=ReaderError('Nguồn mô phỏng chưa cho đọc thân bài')),patch('agent.article_chat.get_client',return_value=model):r,status=ask_article({'article_id':aid,'action':'ask','message':'Riêng quý hay lũy kế?'})
 assert status==200 and r['article']['level']=='description' and 'mô tả RSS' in r['content_label'];return {'summary':'Câu trả lời ghi rõ chỉ dựa mô tả RSS, không giả đã đọc thân bài','status':status,'response':r}
case('C03','Chat AI','Hỏi kỳ số liệu khi chỉ có mô tả RSS','Giữ đúng mức đọc và nguồn của bài','RSS/model mô phỏng',description)
jobs.stop_workers();print('API UAT',len(cases),'pass',sum(r['status']=='Đạt' for r in cases),'fail',sum(r['status']=='Lỗi' for r in cases))
