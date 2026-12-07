import sys,json,re,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path('D:\\Graduate project\\Graduate project');OUT=ROOT/'docs/verification/system-audit/fixes-20261203';BASE='http://127.0.0.1:5012';shots=[];calls=[];errors=[];turns=[]
def shot(page,name,purpose,kind='saved real data'):
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),name
 page.screenshot(path=str(OUT/'images'/name));shots.append({'file':name,'route':page.url,'purpose':purpose,'kind':kind,'viewport':page.viewport_size,'zoom':page.evaluate('getComputedStyle(document.documentElement).zoom')})
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);context=b.new_context(viewport={'width':1440,'height':900},device_scale_factor=1);p=context.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
 dashboard=(OUT/'fixtures/dashboard.json').read_text(encoding='utf-8');p.route('**/api/dashboard/summary',lambda r:r.fulfill(content_type='application/json',body=dashboard))
 # Reproduce the archived assets against the exact same real-data payload for the matched pair.
 old=(OUT/'fixtures/before-templates__components__chatbot.html').read_text(encoding='utf-8').replace('{{ title }}','Tổng quan')
 def before_html(route):
  res=route.fetch();text=res.text();text=re.sub(r'<section id="chatPanel".*?</section>',lambda m:old,text,flags=re.S);route.fulfill(response=res,body=text)
 p.route(BASE+'/',before_html);p.route('**/static/js/chatbot.js*',lambda r:r.fulfill(content_type='application/javascript',body=(OUT/'fixtures/before-static__js__chatbot.js').read_text(encoding='utf-8')));p.route('**/static/js/shell.js*',lambda r:r.fulfill(content_type='application/javascript',body=(OUT/'fixtures/before-static__js__shell.js').read_text(encoding='utf-8')));p.route('**/static/css/chatbot.css*',lambda r:r.fulfill(content_type='text/css',body=(ROOT/'static/css/chatbot.css').read_text(encoding='utf-8').split('.chat-status-details{')[0]))
 p.goto(BASE+'/');p.wait_for_function('()=>document.querySelector("#vnindexValue").textContent!=="—"');p.locator('#chatBubble').click();p.wait_for_selector('#chatQuick button');p.wait_for_function('()=>!document.querySelector("[data-ollama-status]").textContent.startsWith("Đang kiểm tra")');shot(p,'00-chatbot-truoc-tong-quan.png','Lời mở đầu và gợi ý trước sửa, cùng dữ liệu/vị trí/kích thước','archived before assets + same saved real payload')
 for pattern in [BASE+'/','**/static/js/chatbot.js*','**/static/js/shell.js*','**/static/css/chatbot.css*']:p.unroute(pattern)
 p.evaluate("localStorage.removeItem('ai-stock.chat.global.v2')");p.reload();p.locator('#chatBubble').click();p.wait_for_selector('#chatQuick button');p.wait_for_function('()=>document.querySelector("[data-chat-ai-status]").textContent.includes("Sẵn sàng")');shot(p,'00-chatbot-sau-tong-quan.png','Trợ lý AI Stock, lời chào tự nhiên, gợi ý không có mã này khi chưa chọn mã');assert p.locator('#chatQuick button').count()==2;assert 'mã này' not in p.locator('#chatQuick').inner_text()
 p.locator('#chatClose').click();shot(p,'01-tong-quan-desktop.png','VNINDEX, VN30, ngày phiên và danh mục trong cùng viewport')
 p.goto(BASE+'/screener');p.wait_for_selector('#screeningBody .ticker-link');shot(p,'02-bo-loc-desktop.png','Kết quả đã lưu, bảng và bộ lọc sát nhau, đủ cột trên desktop')
 p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.wait_for_function('()=>window.analysisChatContext?.job_id==="audit-pvd-20261120"');p.locator('[data-tab="fundamental"]').click();p.locator('#valuationGroup').wait_for();p.locator('#valuationGroup').evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-84)');shot(p,'05-bctc-pvd-quy.png','EPS TTM ước tính, P/E, P/B tại giá 20/11/2026; dữ liệu phát lại','captured finance replay + reviewed official inputs')
 quarter=p.locator('.valuation-values .data-cell strong').all_inner_texts();assert quarter[:3]==['16,61','0,87','975'],quarter
 p.locator('input[name="valuationMode"][value="year"]').check();year=p.locator('.valuation-values .data-cell strong').all_inner_texts();assert year[:3]==['15,17','0,94','1.868'],year;shot(p,'05b-bctc-pvd-nam.png','Tỷ số năm 2025 FHSC giữ nguyên, ngày giá chưa xác minh','captured finance replay')
 p.locator('input[name="valuationMode"][value="quarter"]').check();p.locator('#chatBubble').click();p.wait_for_function('()=>document.querySelector("#chatQuick").textContent.includes("PVD")');shot(p,'11-chatbot-goi-y-pvd.png','Gợi ý lấy mã PVD từ bản lịch sử đang mở','captured finance replay')
 def turn_count():
  key=p.evaluate("JSON.parse(localStorage.getItem('ai-stock.chat.global.v2')).id");return key,p.request.get(BASE+'/api/chat/conversations/'+key).json()
 key,d=turn_count();n=len(d['turns']);button=p.locator('#chatQuick button').filter(has_text='Trong 5 phiên').first
 with p.expect_response(lambda r:'/turns' in r.url and r.request.method=='POST') as answer:button.click()
 r=answer.value.json();assert answer.value.status==200;turns.append(r['response']);p.wait_for_function('(n)=>document.querySelectorAll("#chatMessages .user").length>n',arg=n);p.wait_for_function('()=>document.querySelector("#chatQuick").textContent.includes("Còn so với VN30")');shot(p,'12-chatbot-bam-goi-y.png','Một câu bấm tạo một lượt trả lời, có hai ngày, chênh lệch và nguồn','historical saved replay, deterministic chat')
 _,d=turn_count();assert len(d['turns'])==n+1;first=r['response']['evidence']['relative'];follow=p.locator('#chatQuick button').filter(has_text='Còn so với VN30');follow.focus()
 with p.expect_response(lambda r:'/turns' in r.url and r.request.method=='POST') as answer:p.keyboard.press('Enter')
 r=answer.value.json();turns.append(r['response']);second=r['response']['evidence']['relative'];assert (first['start_date'],first['end_date'])==(second['start_date'],second['end_date']);p.wait_for_timeout(400);p.set_viewport_size({'width':390,'height':844});shot(p,'13-chatbot-mobile.png','Đọc câu hỏi, câu trả lời và nút gợi ý trên 390×844','historical replay, mobile viewport')
 p.set_viewport_size({'width':1440,'height':900});p.locator('#chatClose').click();p.goto(BASE+'/watchlist');p.wait_for_selector('#watchBody .ticker-link');shot(p,'07-danh-sach-theo-doi.png','Ngày giá, ngày điểm/tín hiệu và thao tác vẫn riêng biệt')
 p.goto(BASE+'/portfolio');p.wait_for_selector('#portfolioBody .ticker-link');shot(p,'08-danh-muc.png','Số lượng, giá vốn, giá định giá và lãi/lỗ danh mục QA sao chép')
 p.goto(BASE+'/ai-reports');p.wait_for_timeout(800);shot(p,'09-bao-cao-tin-hieu.png','Mã, lý do và ngày dữ liệu của tín hiệu')
 p.goto(BASE+'/news');p.wait_for_selector('#newsMonitor');p.wait_for_timeout(1000);shot(p,'10-rss-phobert.png','Kho tin RSS đã lưu và trạng thái cảm xúc, không tự cập nhật nguồn')
 p.goto(BASE+'/analysis/ACB');p.wait_for_function('()=>window.analysisChatContext?.symbol==="ACB"');p.locator('[data-tab="fundamental"]').click();p.wait_for_selector('#valuationGroup');p.locator('#valuationGroup').evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-84)');shot(p,'05c-bctc-acb-ngan-hang.png','BCTC ngân hàng, giữ thiếu dữ liệu cho chỉ tiêu chưa chốt phương pháp')
 assert not errors,errors;b.close()
OUT.joinpath('api/ui-screens-chat.json').write_text(json.dumps({'images':shots,'turns':turns,'quarter_display':quarter,'year_display':year,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');print('screens and suggestions PASS',len(shots),'images',len(turns),'turns')
