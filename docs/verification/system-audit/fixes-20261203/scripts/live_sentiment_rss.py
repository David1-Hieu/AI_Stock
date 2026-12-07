import json,time,requests,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path('D:\\Graduate project\\Graduate project');OUT=ROOT/'docs/verification/system-audit/fixes-20261203';BASE='http://127.0.0.1:5012';results=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900},device_scale_factor=1);p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.locator('#manualSentiment summary').click();p.locator('#sentimentText').fill('Hòa Phát ghi nhận lợi nhuận tăng mạnh trong quý III.');started=time.perf_counter()
 with p.expect_response(lambda r:r.url.endswith('/api/ai/sentiment/predict'),timeout=120000) as answer:p.locator('#sentimentSubmit').click()
 response=answer.value;results.append({'input':'Hòa Phát ghi nhận lợi nhuận tăng mạnh trong quý III.','status':response.status,'seconds':round(time.perf_counter()-started,3),'response':response.json(),'kind':'real checkpoint / illustrative title, not held-out evaluation'});assert response.status==200
 p.wait_for_selector('#sentimentResult:not([hidden])');p.locator('#manualSentiment').evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-84)');p.screenshot(path=str(OUT/'images/10b-phobert-suy-luan-that.png'));b.close()
for text in ['Doanh nghiệp công bố lịch họp đại hội đồng cổ đông thường niên.','Công ty bị xử phạt do vi phạm công bố thông tin.','']:
 start=time.perf_counter();r=requests.post(BASE+'/api/ai/sentiment/predict',json={'text':text},timeout=60);results.append({'input':text,'status':r.status_code,'seconds':round(time.perf_counter()-start,3),'response':r.json(),'kind':'real inference' if text else 'input validation'});assert r.status_code==(200 if text else 400)
status=requests.get(BASE+'/api/ai/sentiment/status',timeout=20).json();OUT.joinpath('api/phobert-real.json').write_text(json.dumps({'samples':results,'model':status,'independent_test_set':None,'macro_f1':None,'reason':'No independent held-out labeled set with checkpoint lineage in this repository'},ensure_ascii=False,indent=2),encoding='utf-8');print('PhoBERT real',status,flush=True)
for i in [1,2]:
 start=time.perf_counter();r=requests.post(BASE+'/api/portfolio/news/refresh',json={},timeout=180);value={'status':r.status_code,'seconds':round(time.perf_counter()-start,3),'response':r.json()};OUT.joinpath('api/rss-live-'+str(i)+'.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');print('RSS refresh',i,value,flush=True)
feed=requests.get(BASE+'/api/portfolio/news',timeout=30).json();OUT.joinpath('api/rss-live-feed.json').write_text(json.dumps(feed,ensure_ascii=False,indent=2),encoding='utf-8');print('RSS cached',len(feed.get('data',[])),feed.get('last_success_at'))
