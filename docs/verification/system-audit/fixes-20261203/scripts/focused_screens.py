import json
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:5012';shots=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars']);p=b.new_page(viewport={'width':1440,'height':900})
 def shot(name,selector,purpose):
  p.locator(selector).evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-88)');p.wait_for_timeout(150);p.screenshot(path=str(OUT/'images'/name));shots.append({'file':name,'route':p.url,'purpose':purpose})
 p.goto(BASE+'/analysis/HPG');p.wait_for_function('()=>window.analysisChatContext?.analysis_context_id');p.locator('[data-tab="technical"]').click();shot('03b-ky-thuat-hpg-bieu-do.png','#tab-technical','Biểu đồ nến và khối lượng HPG trên kết quả live đã lưu');p.locator('[data-tab="fundamental"]').click();shot('04b-dinh-gia-hpg-live.png','#valuationGroup','Các giá trị định giá HPG từ kết quả API thật');p.locator('[data-tab="monitor"]').click();shot('06-theo-doi-5-phien-hpg.png','#tab-monitor','Hai mốc và các chỉ tiêu 5 phiên HPG đầy đủ')
 p.goto(BASE+'/analysis/PVD?job=audit-pvd-20261120');p.wait_for_function('()=>window.analysisChatContext?.job_id==="audit-pvd-20261120"');p.locator('[data-tab="fundamental"]').click();section=p.locator('.analysis-subpanel').filter(has=p.locator('h3',has_text='Tăng trưởng'));section.evaluate('e=>window.scrollTo(0,scrollY+e.getBoundingClientRect().top-88)');p.wait_for_timeout(100);p.screenshot(path=str(OUT/'images/05d-pvd-yoy-quy.png'));shots.append({'file':'05d-pvd-yoy-quy.png','route':p.url,'purpose':'Revenue/Profit YoY 25,0% và -70,5% Q3/2026 từ payload phát lại'})
 b.close()
OUT.joinpath('api/focused-screens.json').write_text(json.dumps(shots,ensure_ascii=False,indent=2),encoding='utf-8');print('PASS focused screenshots',len(shots))
