import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from services.analysis_jobs import connection
OUT=Path('docs/verification/global-chat');BASE='http://127.0.0.1:5000';report={}
with connection() as c:before=c.execute('SELECT COUNT(*) FROM analysis_jobs').fetchone()[0]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1440,'height':900});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(BASE+'/screener');p.wait_for_timeout(800);p.locator('#reloadScreening').click();p.wait_for_timeout(500);report['screener_rows']=p.locator('#screeningBody tr').count();p.locator('#screenerSortSelect').select_option(index=1);p.locator('#screenerSortDirection').click();p.screenshot(path=str(OUT/'screener-regression.png'));report['screener_text']=p.locator('#screeningMeta').inner_text()
 p.goto(BASE+'/analysis/HPG');p.wait_for_function('()=>window.analysisChatContext?.analysis_context_id',timeout=20000);p.locator('#analysisSymbolInput').fill('HPG')
 with p.expect_response(lambda r:'/api/analysis-jobs' in r.url and r.request.method=='POST') as analysis:p.locator('#analysisSymbolForm button[type=submit]').click()
 report['analysis_status']=analysis.value.status;report['analysis_job']=analysis.value.json()['job']['id'];p.wait_for_timeout(500);report['analysis_context']=p.evaluate('window.analysisChatContext');p.screenshot(path=str(OUT/'analysis-regression.png'))
 # Ask an unavailable historical RSI to expose the explicit analysis action. Existing HPG job is reused.
 p.locator('#chatBubble').click();p.wait_for_timeout(400);p.locator('#chatInput').fill('RSI HPG ngày 01/01/2020?');p.locator('#chatForm button[type=submit]').click();button=p.locator('#chatMessages button').filter(has_text='Phân tích HPG');button.wait_for()
 with p.expect_response(lambda r:'/analyze' in r.url and r.request.method=='POST') as started:button.click()
 report['explicit_analysis_status']=started.value.status;report['explicit_analysis_result']=started.value.json();p.wait_for_timeout(600);report['job_bar']=p.locator('#chatAnalysisJobs').inner_text();report['errors']=errors;b.close()
with connection() as c:after=c.execute('SELECT COUNT(*) FROM analysis_jobs').fetchone()[0]
report['analysis_job_count_before']=before;report['analysis_job_count_after']=after;assert before==after,report;assert report['explicit_analysis_result']['created'] is False;assert not report['errors'];OUT.joinpath('regression-ui-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False)[:1500])
