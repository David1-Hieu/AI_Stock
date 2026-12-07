import json
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path('D:\\Graduate project\\Graduate project\\docs\\verification\\system-audit\\fixes-20261203\\layout');watch=(out/'watchlist-payload.json').read_text(encoding='utf-8');results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'],args=['--disable-features=OverlayScrollbar']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 for phase in ('before','after'):
  page.unroute_all();page.route('**/api/watchlist',lambda r:r.fulfill(content_type='application/json',body=watch))
  if phase=='before':page.route('**/static/css/usability.css*',lambda r:r.fulfill(content_type='text/css',body=(out/'usability-before.css').read_text(encoding='utf-8')))
  for route in ('screener','watchlist'):
   for w,h in [(1440,900),(1024,768),(390,844),(1440,540)]:
    for rows in (1,40):
     page.set_viewport_size({'width':w,'height':h});page.goto('http://127.0.0.1:5000/'+route);page.locator('.table-panel tbody .ticker-link').first.wait_for();wrap=page.locator('.table-panel .table-wrap')
     page.eval_on_selector('.table-panel tbody','(el,n)=>{const sample=el.querySelector("tr").cloneNode(true);el.replaceChildren();for(let i=0;i<n;i++)el.append(sample.cloneNode(true))}',rows)
     page.evaluate('document.querySelector(".table-panel").dataset.layoutFixture="Rows cloned for layout only; database unchanged"');page.wait_for_timeout(50)
     d=wrap.evaluate('e=>({client:e.clientWidth,width:e.scrollWidth,height:e.clientHeight,scrollHeight:e.scrollHeight,max:getComputedStyle(e).maxHeight})');record={'phase':phase,'route':route,'viewport':[w,h],'rows':rows,'table':d};results.append(record)
     if phase=='after':
      assert page.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth+1'),record
      assert d['scrollHeight']<=d['height']+1,record
      if w==1440:assert d['width']<=d['client']+1,record
     if rows==40:
      wrap.evaluate('e=>window.scrollTo(0,window.scrollY+e.getBoundingClientRect().top-180)');page.wait_for_timeout(70);rect=wrap.bounding_box();start=page.evaluate('scrollY');page.mouse.move(rect['x']+min(140,rect['width']/2),min(h-60,rect['y']+120));page.mouse.wheel(0,420);page.wait_for_timeout(220);record['wheel']={'pageDelta':page.evaluate('scrollY')-start,'tableY':wrap.evaluate('e=>e.scrollTop')}
      if phase=='after':assert record['wheel']['pageDelta']>0 and record['wheel']['tableY']==0,record
      if w==1440 and h==900:page.screenshot(path=str(out/f'{phase}-{route}-many-wheel.png'))
     if phase=='after' and w<1440:
      wrap.evaluate('e=>e.scrollLeft=0');wrap.focus();page.keyboard.press('ArrowRight');page.wait_for_timeout(200);record['keyboardX']=wrap.evaluate('e=>e.scrollLeft');assert record['keyboardX']>0,record
      wrap.evaluate('e=>e.scrollLeft=e.scrollWidth');page.wait_for_timeout(50);last=page.locator('.table-panel tbody tr').first.locator('td').last.bounding_box();box=wrap.bounding_box();assert last['x']+last['width']<=box['x']+box['width']+1,record
      if w==390 and rows==1:page.screenshot(path=str(out/f'after-{route}-mobile-last-column.png'))
     if phase=='after' and w==1440 and h==540 and rows==1:
      sidebar=page.locator('#sidebar');page.mouse.move(100,220);page.mouse.wheel(0,1000);page.wait_for_timeout(150);settings=page.locator('#sidebar a[href="/settings"]');box=settings.bounding_box();record['sidebarY']=sidebar.evaluate('e=>e.scrollTop');assert box['y']>=0 and box['y']+box['height']<=h,record;settings.focus();assert settings.evaluate('e=>document.activeElement===e');page.screenshot(path=str(out/f'after-{route}-short-sidebar.png'))
 # Native horizontal scrollbar drag, including its hover colour.
 page.set_viewport_size({'width':1024,'height':768});page.goto('http://127.0.0.1:5000/screener');page.locator('#screeningBody .ticker-link').first.wait_for();wrap=page.locator('.screener-results-panel .table-wrap');wrap.evaluate('e=>{e.scrollLeft=0;window.scrollTo(0,document.documentElement.scrollHeight)}');page.wait_for_timeout(100);box=wrap.bounding_box();page.mouse.move(box['x']+30,box['y']+box['height']-4);page.mouse.down();page.mouse.move(box['x']+box['width']-20,box['y']+box['height']-4,steps=15);page.mouse.up();page.wait_for_timeout(150);drag=wrap.evaluate('e=>e.scrollLeft');assert drag>0;results.append({'native_horizontal_drag':drag});page.screenshot(path=str(out/'after-native-drag.png'))
 page.emulate_media(forced_colors='active');page.reload();page.locator('#screeningBody .ticker-link').first.wait_for();hc=page.eval_on_selector('.table-wrap','e=>({bar:getComputedStyle(e,"::-webkit-scrollbar").width,thumb:getComputedStyle(e,"::-webkit-scrollbar-thumb").backgroundColor,color:getComputedStyle(e).scrollbarColor,scheme:getComputedStyle(document.documentElement).colorScheme})');assert hc['bar']=='auto' and hc['color']=='auto',hc;results.append({'forced_colors':hc});page.screenshot(path=str(out/'after-forced-colors.png'));page.emulate_media(forced_colors='none')
 mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);p=mobile.new_page();p.route('**/api/watchlist',lambda r:r.fulfill(content_type='application/json',body=watch));p.goto('http://127.0.0.1:5000/watchlist');p.locator('#watchBody .ticker-link').first.wait_for();p.eval_on_selector('.watchlist-panel .table-wrap','e=>window.scrollTo(0,window.scrollY+e.getBoundingClientRect().top-180)');cdp=mobile.new_cdp_session(p)
 for i in range(9):
  cdp.send('Input.dispatchTouchEvent',{'type':'touchStart' if i==0 else 'touchMove','touchPoints':[{'x':290-i*25,'y':320}]});p.wait_for_timeout(35)
 cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});p.wait_for_timeout(300);touch=p.eval_on_selector('.watchlist-panel .table-wrap','e=>e.scrollLeft');assert touch>0,{'touch':touch,'scroll':p.eval_on_selector('.watchlist-panel .table-wrap','e=>({x:e.scrollLeft,w:e.clientWidth,sw:e.scrollWidth,rect:e.getBoundingClientRect().toJSON(),touch:getComputedStyle(e).touchAction})')};results.append({'native_touch_swipe_x':touch});assert not errors,errors;browser.close()
out.joinpath('interaction-results.json').write_text(json.dumps({'cases':results,'js_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');print('PASS',len(results),'cases; drag',drag,'touch',touch,'forced colors',hc)
