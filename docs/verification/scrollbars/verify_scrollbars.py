import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path(__file__).parent;phase=sys.argv[1] if len(sys.argv)>1 else 'before';results=[]
SCRIPT="""()=>{const nodes=[document.documentElement,document.body,document.querySelector('.sidebar'),document.querySelector('.sidebar nav'),document.querySelector('.table-panel .table-wrap'),document.querySelector('.table-panel table')];return nodes.filter(Boolean).map(e=>{const c=getComputedStyle(e);return {tag:e.tagName,class:e.className,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,clientHeight:e.clientHeight,scrollHeight:e.scrollHeight,overflowX:c.overflowX,overflowY:c.overflowY,height:c.height,maxHeight:c.maxHeight,minWidth:c.minWidth,gutter:c.scrollbarGutter,scrollbarWidth:c.scrollbarWidth,scrollbarColor:c.scrollbarColor,thumb:getComputedStyle(e,'::-webkit-scrollbar-thumb').backgroundColor,track:getComputedStyle(e,'::-webkit-scrollbar-track').backgroundColor,bar:getComputedStyle(e,'::-webkit-scrollbar').width}})}"""
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='msedge',headless=True,ignore_default_args=['--hide-scrollbars'],args=['--disable-features=OverlayScrollbar']);page=browser.new_page();watch=(out/'watchlist-payload.json').read_text(encoding='utf-8');
 if phase=='before':page.route('**/static/css/usability.css*',lambda route:route.fulfill(content_type='text/css',body=(out/'usability-before.css').read_text(encoding='utf-8')))
 page.route('**/api/watchlist',lambda route:route.fulfill(status=200,content_type='application/json',body=watch));page.on('pageerror',lambda e:print('JS error',e))
 for route in ('screener','watchlist'):
  for w,h in [(1440,900),(1024,768),(390,844),(1440,540)]:
   page.set_viewport_size({'width':w,'height':h});page.goto('http://127.0.0.1:5000/'+route);page.wait_for_timeout(650);page.locator('.table-panel tbody .ticker-link').first.wait_for();page.evaluate('window.scrollTo(0,0)')
   result={'route':route,'viewport':[w,h],'nodes':page.evaluate(SCRIPT),'documentOverflow':page.evaluate('document.documentElement.scrollWidth>innerWidth')};results.append(result)
   page.screenshot(path=str(out/f'{phase}-{route}-{w}x{h}.png'))
   if w==1440 and h==900:print(json.dumps(result,ensure_ascii=False),flush=True)
 browser.close()
out.joinpath(phase+'-inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
