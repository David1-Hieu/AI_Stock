import json,sqlite3
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:5012';phase=__import__('sys').argv[1];proof={}
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900},device_scale_factor=1);errors=[];
 if phase=='before':
  for name in ['analysis_page','reports_page']:
   p.route('**/static/js/'+name+'.js*',lambda r,request,name=name:r.fulfill(content_type='application/javascript',body=(OUT/'before'/('static__js__'+name+'.js')).read_text(encoding='utf-8')))
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(BASE+'/ai-reports');p.wait_for_selector('.report-row');p.wait_for_timeout(300);rows=p.locator('.report-row');labels=rows.locator('.report-action').all_inner_texts();expected='Theo dõi' if phase=='before' else 'Không có tín hiệu kích hoạt';assert labels[0]==expected,labels;p.screenshot(path=str(OUT/'images'/('M04-'+phase+'.png')));proof['M04']={'symbol':'PVD','analysis_date':'2026-12-01','api':p.request.get(BASE+'/api/recommendations/latest').json(),'ui_actions':labels,'viewport':[1440,900],'scroll':p.evaluate('scrollY'),'route':p.url}
 p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.wait_for_function('()=>window.analysisChatContext?.job_id==="audit-pvd-20261120"');p.locator('[data-tab="overview"]').click();p.locator('#manualSentiment').evaluate('e=>e.open=true');p.locator('#scoreStrip').evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-84)');p.wait_for_timeout(200);text=p.locator('#tab-overview').inner_text();assert ('28/100' in text) if phase=='before' else ('51' in text and '28/100' not in text),text;p.screenshot(path=str(OUT/'images'/('F04-'+phase+'.png')));proof['F04']={'symbol':'PVD','price_date':'2026-11-20','financial_period':'2026-Q3','job':p.request.get(BASE+'/api/analysis-jobs/audit-pvd-20261120').json(),'ui_summary':text,'ui_score_strip':p.locator('#scoreStrip').inner_text(),'viewport':[1440,900],'scroll':p.evaluate('scrollY'),'route':p.url};proof['page_errors']=errors;assert not errors;b.close()
with sqlite3.connect(OUT/'qa.sqlite') as c:
 c.row_factory=sqlite3.Row;proof['source_recommendations']=[dict(r) for r in c.execute("SELECT * FROM recommendations WHERE symbol='PVD' ORDER BY analysis_date DESC")];proof['source_job']=[dict(r) for r in c.execute("SELECT id,symbol,params_json,state,price_date,financial_periods_json,created_at,started_at,finished_at,revision FROM analysis_jobs WHERE id='audit-pvd-20261120'")]
(OUT/'api'/('two-defects-'+phase+'.json')).write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8');print(phase,'M04',labels,'F04',proof['F04']['ui_score_strip'].splitlines()[:5])

