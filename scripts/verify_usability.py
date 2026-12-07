"""UI verification against real Flask with explicitly replayed stock providers.
SQLite is an isolated backup. Production financial functions and data are untouched.
"""
from contextlib import closing
import argparse,copy,json,os,sqlite3,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_quarterly_valuation import QuarterlyValuationTests
from test_valuation_registry_restart import RegistryRestartTests
from app import create_app
from batch_collect import make_stock_row
parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['before','review','after'],default='after');parser.add_argument('--interactions-only',action='store_true');args=parser.parse_args()
out=ROOT/'docs/verification/usability-refinement';out.mkdir(parents=True,exist_ok=True)
reference=out/'qa-baseline.sqlite'
if not reference.exists():
 with closing(sqlite3.connect(ROOT/'data/stock_analyze.db')) as src,closing(sqlite3.connect(reference)) as dest:src.backup(dest)
p=QuarterlyValuationTests('test_endpoint_replay_preserves_scoring_and_annual_contract');p.test_endpoint_replay_preserves_scoring_and_annual_contract()
h=RegistryRestartTests('test_persistent_hpg_flask_endpoint');h.test_persistent_hpg_flask_endpoint()
bundles={'PVD':p.payload,'HPG':h.payload};state={'finance_error':False,'price_error':False,'delay':.4,'price_delay':.12,'partial':False};events=[]
def valid(s):return {'valid':True,'symbol':s,'is_bank':False}
def technical(s,chart_days=90):
 if state['price_error']:
  from services.market_data_service import MarketDataError
  raise MarketDataError('market_rate_limited','QA: nguồn giá giới hạn lượt gọi.')
 time.sleep(state['price_delay']);b=bundles[s];return copy.deepcopy(b['technical']),copy.deepcopy(b['chart'])
def full(s,chart_days=90):
 events.append({'step':'finance','symbol':s,'at':time.time()});time.sleep(state['delay'])
 if state['finance_error']:raise RuntimeError('QA FHSC timeout')
 b=copy.deepcopy(bundles[s])
 if state['partial']:
  b['errors']={'fundamental':'QA: thiếu lợi nhuận một quý trong TTM.'}
  q=b['fundamental']['quarterly_valuation_ratios'][0]['display_valuation']
  q['pe'].update(value=None,reason='QA: thiếu một quý trong TTM.')
  q['eps_ttm'].update(value=None,reason='QA: thiếu lợi nhuận một quý.')
 return b
def collect(symbol,**kwargs):
 s=symbol
 if s not in bundles:raise RuntimeError('QA missing symbol')
 b=bundles[s];return make_stock_row(s,b['technical'],b['fundamental'])
manifest={'phase':args.phase,'mode':'QA Flask; stock provider replay of reviewed HPG/PVD fixtures; isolated SQLite backup; no fresh FHSC claims','pages':[],'checks':[],'events':events}
with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/qa.sqlite','NEWS_SCHEDULER_ENABLED':'false'}),patch('services.symbol_validation_service.validate_analysis_symbol',side_effect=valid),patch('services.analysis_service.build_technical_bundle',side_effect=technical),patch('services.analysis_service.get_analysis_bundle',side_effect=full),patch('services.screener_service.collect_one_symbol',side_effect=collect),patch('services.screener_service._enrich_relative_strength',return_value={}),patch('services.screener_service.CACHE_DIR',Path(tmp)/'cache'),patch('services.screener_service.WEB_RESULT_PATH',Path(tmp)/'latest.json'):
 with closing(sqlite3.connect(reference)) as src,closing(sqlite3.connect(tmp+'/qa.sqlite')) as dest:src.backup(dest)
 app=create_app();server=make_server('127.0.0.1',0,app,threaded=True);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];network=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.on('response',lambda r:network.append({'url':r.url,'status':r.status}) if '/api/' in r.url else None)
   routes=[('dashboard','/'),('screener','/screener'),('analysis-empty','/analysis'),('watchlist','/watchlist'),('portfolio','/portfolio'),('reports','/ai-reports'),('news','/news'),('settings','/settings'),('analysis-HPG','/analysis/HPG')]
   if args.interactions_only:manifest['pages']=json.loads((out/(args.phase+'-manifest.json')).read_text(encoding='utf8'))['pages']
   for width,height in ([] if args.interactions_only else [(1440,900),(1024,900),(390,844)]):
    page.set_viewport_size({'width':width,'height':height})
    for name,route in routes:
     page.goto(base+route,wait_until='networkidle');page.wait_for_timeout(150)
     if name=='analysis-HPG':page.wait_for_selector('.finance-status',state='attached')
     item={'name':name,'width':width,'height':height,'document_height':page.evaluate('document.documentElement.scrollHeight'),'overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth'),'js_errors':list(errors)}
     for selector,key in [('#portfolioNews .news-card h3','first_news'),('#marketChart','chart'),('#screeningBody tr','first_screener_row')]:
      if page.locator(selector).count():item[key]=page.locator(selector).first.bounding_box()
     stem=f'{args.phase}-{name}-{width}';page.screenshot(path=str(out/(stem+'-full.png')),full_page=True)
     if name in ['dashboard','reports','news']:page.screenshot(path=str(out/(stem+'-first.png')),full_page=False)
     if name=='analysis-HPG':
      for tab in ['technical','fundamental']:
       page.locator(f'[data-tab="{tab}"]').click();page.wait_for_timeout(150);page.evaluate('scrollTo(0,0)');page.screenshot(path=str(out/(stem+'-'+tab+'.png')),full_page=True)
      item['quarter_values']=page.locator('.valuation-values .data-cell strong').all_inner_texts()
      page.locator('input[name="valuationMode"][value="year"]').check();item['year_values']=page.locator('.valuation-values .data-cell strong').all_inner_texts()
     manifest['pages'].append(item)
     (out/(args.phase+'-manifest.json')).write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
     print(json.dumps({'phase':args.phase,'page':name,'width':width,'height':item['document_height'],'overflow':item['overflow']},ensure_ascii=False),flush=True)
   if args.phase=='after':
    from database import upsert_analysis_snapshot_v2
    for ticker in ['HPG','PVD']:
     t=bundles[ticker]['technical'];upsert_analysis_snapshot_v2({'symbol':ticker,'trade_date':t['last_date'],'close':t['last_price'],'is_benchmark':0,'source':'QA reviewed replay'})
    assert all(not x['overflow'] for x in manifest['pages']),[x for x in manifest['pages'] if x['overflow']]
    assert not errors,errors
    page.set_viewport_size({'width':1440,'height':900})
    # Actual routes and actual browser events, stock providers explicitly replayed.
    page.goto(base+'/screener',wait_until='networkidle');page.locator('#newScreeningSet').click();page.locator('#screenerSymbolInput').fill('HPG');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled");assert 'HPG' in page.locator('#screeningBody').inner_text() and 'N/A' not in page.locator('#screeningBody').inner_text(),page.locator('#screeningBody').inner_text()
    page.screenshot(path=str(out/'after-screener-one-row.png'),full_page=True)
    page.locator('#screenerSymbolInput').fill('HPG,PVD,ACB');page.locator('#runScreening').click();page.wait_for_function("!document.querySelector('#runScreening').disabled");assert 'Kết quả một phần' in page.locator('#screeningMeta').inner_text(),page.locator('#screeningMeta').inner_text()
    assert 'HPG' in page.locator('#screeningBody').inner_text() and 'PVD' in page.locator('#screeningBody').inner_text()
    page.locator('#screenerSortSelect').select_option('symbol');page.locator('#screenerSortDirection').click()
    page.locator('.advanced-filters summary').click();page.locator('#filterFinalMin').fill('99');page.locator('.advanced-filters summary').click();page.locator('.advanced-filters summary').click();assert page.locator('#filterFinalMin').input_value()=='99';page.locator('#resetScreenerFilters').click()
    page.screenshot(path=str(out/'after-screener-multiple-partial.png'),full_page=True)
    manifest['checks'].append('screener one/multiple symbols, partial source result, sorting and filter persistence')
    # One Analysis click starts price first and full analysis automatically.
    state.update(price_delay=1.3,delay=3)
    page.goto(base+'/analysis',wait_until='networkidle');page.locator('#analysisSymbolInput').fill('HPG');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/HPG');page.wait_for_selector('#analysisLoading',state='visible');page.screenshot(path=str(out/'after-analysis-price-loading.png'),full_page=True)
    page.wait_for_selector('.ohlcv-chart',state='attached');page.wait_for_selector('.finance-loading',state='attached');assert page.locator('[data-tab="overview"]').get_attribute('aria-selected')=='true'
    page.locator('[data-tab="fundamental"]').click();page.screenshot(path=str(out/'after-analysis-finance-loading.png'),full_page=True)
    page.wait_for_selector('.finance-status',state='attached');assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['6,29','1,16','3.251']
    assert '62,21' in page.locator('#tab-fundamental').inner_text()
    page.screenshot(path=str(out/'after-HPG-fundamental-localized.png'),full_page=True)
    before_events=len(events);page.locator('[data-tab="technical"]').click();page.locator('[data-tab="fundamental"]').click();assert len(events)==before_events
    page.locator('input[name="valuationMode"][value="year"]').check();assert 'Ngày giá FHSC chưa xác minh' in page.locator('#valuationGroup').inner_text()
    page.locator('input[name="valuationMode"][value="quarter"]').check();page.locator('.valuation-method>summary').click();assert 'LNST công ty mẹ 4 quý' in page.locator('.ttm-provenance').inner_text()
    page.locator('[data-tab="overview"]').click();page.locator('[data-tab="overview"]').focus();page.keyboard.press('ArrowRight');assert page.locator('[data-tab="technical"]').get_attribute('aria-selected')=='true'
    state.update(price_delay=.12,delay=.4)
    page.goto(base+'/analysis/PVD',wait_until='networkidle');page.wait_for_selector('.finance-status',state='attached');page.locator('[data-tab="fundamental"]').click();assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['16,61','0,87','975'];page.locator('input[name="valuationMode"][value="year"]').check();assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['15,17','0,94','1.868']
    page.screenshot(path=str(out/'after-PVD-year-2025.png'),full_page=True)
    manifest['checks'].append('automatic price/full, early chart, loading states, no duplicate tab request, keyboard tabs, HPG/PVD quarter/year values')
    # Missing one input does not hide the valid P/B, then real retry handler.
    state['partial']=True;page.goto(base+'/analysis/HPG',wait_until='networkidle');page.wait_for_selector('.finance-status',state='attached');page.locator('[data-tab="fundamental"]').click();assert page.locator('.valuation-values .data-cell strong').all_inner_texts()==['N/A','1,16','N/A'];page.screenshot(path=str(out/'after-analysis-partial.png'),full_page=True);state['partial']=False
    state['finance_error']=True;page.goto(base+'/analysis/HPG',wait_until='networkidle');page.wait_for_selector('#tab-fundamental button',state='attached');assert page.locator('.ohlcv-chart').count()==1;page.locator('[data-tab="fundamental"]').click();page.screenshot(path=str(out/'after-analysis-finance-error.png'),full_page=True);state['finance_error']=False;page.locator('#tab-fundamental button').click();page.wait_for_selector('.finance-status',state='attached');assert page.locator('.valuation-values').count()==1
    state['delay']=2;page.goto(base+'/analysis/HPG',wait_until='domcontentloaded');page.wait_for_selector('.ohlcv-chart',state='attached');page.locator('#analysisSymbolInput').fill('PVD');page.locator('#analysisSymbolForm button').click();page.wait_for_url('**/analysis/PVD');page.wait_for_selector('.finance-status',state='attached');page.wait_for_timeout(2100);assert 'PVD' in page.locator('h1').inner_text();state['delay']=.4
    manifest['checks'].append('per-field N/A, finance failure keeps chart, retry, late response after symbol switch')
    # Private portfolio: add/edit/delete, then empty/multiple holdings.
    page.goto(base+'/portfolio',wait_until='networkidle');assert page.locator('#holdingEditor').is_hidden();page.locator('#toggleHoldingForm').click();page.locator('#holdingSymbol').fill('HPG');page.locator('#holdingQty').fill('100');page.locator('#holdingAvg').fill('20.45');page.locator('#holdingForm button[type="submit"],#holdingForm button:not([type])').click();page.wait_for_selector('#holdingEditor',state='hidden');page.wait_for_function("document.querySelector('#portfolioBody').textContent.includes('HPG')");assert 'HPG' in page.locator('#portfolioBody').inner_text()
    row=page.locator('#portfolioBody tr').filter(has=page.locator('a.ticker-link',has_text='HPG'));row.locator('[data-edit]').click();assert page.locator('#holdingEditor').is_visible();page.locator('#holdingQty').fill('200');page.locator('#holdingForm button:not([type])').click();page.wait_for_selector('#holdingEditor',state='hidden');page.wait_for_function("document.querySelector('#portfolioBody').textContent.includes('200')");assert '200' in row.inner_text();page.screenshot(path=str(out/'after-portfolio-multiple-qa.png'),full_page=True);row.locator('[data-remove]').click();page.wait_for_timeout(250)
    existing=page.request.get(base+'/api/portfolio').json()['data']
    for item in existing:page.request.delete(base+'/api/portfolio/'+item['symbol'])
    page.reload(wait_until='networkidle');assert 'Chưa có vị thế' in page.locator('#portfolioBody').inner_text();page.screenshot(path=str(out/'after-portfolio-empty-qa.png'),full_page=True)
    for item in existing:page.request.post(base+'/api/portfolio',data={'symbol':item['symbol'],'quantity':item['quantity'],'avg_cost':item['avg_cost']})
    page.goto(base+'/watchlist',wait_until='networkidle');page.locator('#watchSymbol').fill('PVD');page.locator('#watchAddForm button').click();page.wait_for_timeout(250);assert 'PVD' in page.locator('#watchBody').inner_text();page.locator('#watchBody tr').filter(has=page.locator('a.ticker-link',has_text='PVD')).locator('[data-remove]').click()
    manifest['checks'].append('private portfolio add/edit/delete, one/multiple/empty; watchlist add/delete')
    page.goto(base+'/ai-reports',wait_until='networkidle');assert page.locator('.report-row').count()==10;page.locator('.report-detail summary').first.click();assert page.locator('.report-detail .data-grid').first.is_visible();page.locator('#moreReports').click();assert page.locator('.report-row').count()==12;assert page.locator('.report-open').first.get_attribute('href').startswith('/analysis/')
    manifest['checks'].append('report evidence expansion, preserved history through show-more and correct analysis links')
    page.set_viewport_size({'width':390,'height':844});page.goto(base+'/news',wait_until='networkidle');assert not page.locator('#newsFilters').evaluate('(el)=>el.open');box=page.locator('.news-card h3').first.bounding_box();assert box['y']+box['height']<844,box
    manifest['news_mobile_first_title']=box
    page.locator('#newsFilters summary').click();page.locator('#newsFilterSymbol').select_option('MBB');page.locator('#newsFilterSource').select_option('VnEconomy');page.locator('#newsFilters summary').click();assert 'MBB' in page.locator('#newsActiveFilters').inner_text();page.locator('#newsFilters summary').click();assert page.locator('#newsFilterSymbol').input_value()=='MBB';page.locator('#resetNewsFilters').click()
    page.locator('.news-sentiment-details summary').first.click();assert page.locator('.news-probabilities').first.is_visible();page.locator('.news-actions button').first.click();assert page.locator('#chatPanel').is_visible();assert 'Giải thích tác động' in page.locator('#chatInput').input_value();page.locator('#chatClose').click()
    page.locator('#navToggle').click();assert page.locator('#sidebar').evaluate('(el)=>el.classList.contains("is-open")');page.keyboard.press('Escape');assert page.locator('#navToggle').get_attribute('aria-expanded')=='false';page.locator('#navToggle').click();page.locator('.nav-group a[href="/ai-reports"]').click();page.wait_for_url('**/ai-reports');assert page.locator('#sidebar').evaluate('(el)=>!el.classList.contains("is-open")')
    chat=page.locator('#chatBubble').bounding_box();header=page.locator('.workspace-header').bounding_box();assert chat['y']>=header['y'] and chat['y']+chat['height']<=header['y']+header['height']
    manifest['checks'].append('mobile first article visible, retained filters, news detail/Ask AI, sidebar navigation/Escape and header Chat AI without overlay')
    # UI-only response scenarios, explicitly separate from real RSS verification.
    saved=page.request.get(base+'/api/portfolio/news').json();scenario=copy.deepcopy(saved);scenario.update(available=False,partial=True,collection_running=True)
    sample=copy.deepcopy(saved['data'][0]);sample.update(title='[QA] HPG và PVD: tiêu đề dài để kiểm tra bài nhiều mã và trạng thái chưa phân loại trên điện thoại',symbols=['HPG','PVD'],source='QA kiểm tra giao diện',label=None,impact_score=None,original_url='https://example.test/ui-scenario',url='https://example.test/ui-scenario');scenario['data']=[sample];scenario['total']=1
    page.route('**/api/portfolio/news',lambda route:route.fulfill(json=scenario));page.goto(base+'/news',wait_until='networkidle');assert page.locator('#refreshPortfolioNews').is_disabled();assert 'Chưa phân loại' in page.locator('.news-meta').inner_text();assert 'HPG, PVD' in page.locator('.news-meta').inner_text();page.screenshot(path=str(out/'after-news-source-error-unclassified-qa.png'),full_page=True)
    scenario['collection_running']=False;page.reload(wait_until='networkidle');assert page.locator('.news-warning').is_visible();assert page.locator('.news-card').count()==1
    page.unroute('**/api/portfolio/news');page.goto(base+'/news',wait_until='networkidle')
    manifest['checks'].append('controlled RSS source error, busy update, long title, multi-symbol and unclassified news remain visible')

    assert not errors,errors

   manifest.update(js_errors=errors,network=network)
   (out/(args.phase+'-manifest.json')).write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
   browser.close()
 finally:server.shutdown()
