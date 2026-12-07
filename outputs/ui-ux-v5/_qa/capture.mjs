import fs from 'node:fs/promises';
import path from 'node:path';
import {browser,delay} from './cdp.mjs';
const phase=process.argv[2]||'before',root=process.cwd(),out=path.join(root,'outputs/ui-ux-v5'),qa=path.join(out,'_qa'),base=process.env.UI_CAPTURE_BASE||'http://127.0.0.1:5014';
const manifest={phase,images:[],metrics:[],events:[],errors:[]};const b=await browser();manifest.browser=b.version.Browser;
const saved='/analysis/PVD?chart_days=90&job=6102659202a041488b018a4a984c1783#overview';
async function save(){await fs.writeFile(path.join(qa,phase+'-manifest.json'),JSON.stringify(manifest,null,2));}
for(const [kind,w,h] of [['desktop',1440,900],['mobile',390,844]]){
 const p=await b.tab(w,h);if(base.endsWith(':5000'))await p.proxyChat(5014);const dir=path.join(out,phase,kind);await fs.mkdir(dir,{recursive:true});
 async function snap(name,title,note=''){
  await p.wait('!document.querySelector("[data-ollama-summary]").textContent.includes("Đang kiểm tra")');await p.screenshot(path.join(dir,name));const r={file:kind+'/'+name,page:title,note,viewport:[w,h],url:await p.eval('location.href'),scroll:await p.eval('({x:scrollX,y:scrollY})')};manifest.images.push(r);await save();console.log('SHOT',phase,r.file,JSON.stringify(r.scroll));
 }
 async function stock(){await p.nav(base+saved,'#analysisQuote .instrument-price');await p.eval('scrollTo(0,0)');}
 try{
 for(const [name,route,sel] of [['01-dashboard','/','#marketChart svg'],['02-screener','/screener','#screeningBody tr'],['03-analysis-overview',saved,'#analysisQuote .instrument-price'],['04-watchlist','/watchlist','tr[data-symbol="PVD"]'],['05-portfolio','/portfolio','#portfolioBody tr'],['06-reports','/ai-reports','.report-row'],['07-news','/news','.news-card'],['08-settings','/settings','[data-ollama-summary]']]){
  await p.nav(base+route,sel);await p.eval('scrollTo(0,0)');await snap(name+'.png',route);
  const metric=await p.eval(`(()=>{const pick=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {x:r.x,y:r.y,w:r.width,h:r.height,font:c.fontSize,pad:c.padding,gap:c.gap,grid:c.gridTemplateColumns,align:c.textAlign}};const tiny=[...document.querySelectorAll('body *')].filter(e=>e.getClientRects().length&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(getComputedStyle(e).fontSize)<12).map(e=>({tag:e.tagName,cls:e.getAttribute('class'),text:e.textContent.trim().slice(0,70),font:getComputedStyle(e).fontSize}));return {tiny,h1:document.querySelectorAll('h1').length,body:document.documentElement.scrollWidth,search:pick('#globalSearch'),chat:pick('#chatBubble'),header:pick('.workspace-header'),lead:pick('.dashboard-lead'),research:pick('.dashboard-research'),quote:pick('.analysis-workbench-head'),row:pick('#screeningBody tr')};})()`);manifest.metrics.push({kind,page:name,...metric});await save();
  if(kind==='mobile'){
   const extra={'01-dashboard':['.portfolio-primary','01a-dashboard-portfolio.png'],'02-screener':['#screeningBody','02a-screener-results.png'],'03-analysis-overview':['#scoreStrip','03a-analysis-overview-details.png'],'07-news':['#portfolioNews','07a-news-articles.png'],'08-settings':['.setting-item:last-child','08a-settings-lower.png']}[name];
   if(extra){await p.at(extra[0],80);await snap(extra[1],route+' detail');}
  }
 }
 await stock();
 for(const [tab,file] of [['technical','09-analysis-technical.png'],['fundamental','10a-analysis-fundamental-quarter.png'],['monitor','11-analysis-five-sessions.png']]){
  await p.click(`.tab[data-tab="${tab}"]`);if(tab==='fundamental')await p.click('input[name="valuationMode"][value="quarter"]');await p.at(tab==='fundamental'?'#valuationGroup':'#tab-'+tab,80);await snap(file,tab);
  if(tab==='technical'&&kind==='mobile'){
   await p.click('[data-chart-range="all"]');await p.at('#tab-technical',80);await snap('09a-analysis-technical-last.png','technical all');await p.click('[data-chart-range="30"]');
  }
  if(tab==='fundamental'){
   if(kind==='mobile'){await p.at('.valuation-values',75);await snap('10a2-analysis-quarter-values.png','quarter values');}
   await p.click('input[name="valuationMode"][value="year"]');await p.at('#valuationGroup',80);await snap('10b-analysis-fundamental-year.png','year');
   if(kind==='mobile'){await p.at('.valuation-values',75);await snap('10b2-analysis-year-values.png','year values');}
  }
 }
 await p.click('.tab[data-tab="fundamental"]');await p.click('input[name="valuationMode"][value="quarter"]');await p.eval('scrollTo(0,0)');await p.click('#chatBubble');await p.visible('#chatQuick button');await snap('12a-chat-open.png','Chat open');
 await p.eval('document.querySelectorAll("#chatQuick button").forEach(e=>{if(e.textContent.includes("RSI"))e.classList.add("qa-rsi-target")})');await p.click('.qa-rsi-target');await p.wait('document.querySelector("#chatMessages .assistant")&&!document.querySelector("#chatMessages .assistant").textContent.includes("Mình đang đọc")');await snap('12b-chat-answer.png','Chat answer');manifest.events.push({kind,chat:await p.eval('document.querySelector("#chatMessages").innerText')});await p.click('#chatClose');
 if(kind==='mobile'){
  await p.eval('scrollTo(0,0)');await p.click('#navToggle');await snap('13-navigation-open.png','Mobile menu');await p.key('Escape');await p.nav(base+'/watchlist','tr[data-symbol="PVD"]');await p.eval('scrollTo(0,348);document.querySelector(".watchlist-panel .table-wrap").scrollLeft=0');await snap('14a-watchlist-first-columns.png','Watchlist first');await p.eval('document.querySelector(".watchlist-panel .table-wrap").scrollLeft=99999');await snap('14b-watchlist-last-columns.png','Watchlist last');
 }else{
  await p.nav(base+'/watchlist','tr[data-symbol="PVD"]');await p.select('#watchSort','symbol');await p.eval('scrollTo(0,147)');await snap('15a-return-watchlist-before.png','Return before');const before=await p.eval('({filter:document.querySelector("#watchFilter").value,sort:document.querySelector("#watchSort").value,y:scrollY})');await p.click('tr[data-symbol="PVD"] .ticker-link');await p.visible('#analysisQuote .instrument-price');await p.eval('scrollTo(0,0)');await snap('15b-return-analysis.png','Return analysis');await p.click('.analysis-back-link');await p.visible('tr[data-symbol="PVD"]');await delay(200);await snap('15c-return-watchlist-after.png','Return after');manifest.events.push({kind,returnBefore:before,returnAfter:await p.eval('({filter:document.querySelector("#watchFilter").value,sort:document.querySelector("#watchSort").value,y:scrollY})')});
 }
 // Preserve V4 file names for additional absolute-coordinate comparison frames.
 const baseline=phase==='before'?manifest:JSON.parse(await fs.readFile(path.join(qa,'before-manifest.json'),'utf8'));
 await stock();
 for(const [old,tab,mode,name] of [['09-analysis-technical.png','technical',null,'20a-technical-same-scroll.png'],['10a-analysis-fundamental-quarter.png','fundamental','quarter','20b-quarter-same-scroll.png'],['10b-analysis-fundamental-year.png','fundamental','year','20c-year-same-scroll.png'],['11-analysis-five-sessions.png','monitor',null,'20d-monitor-same-scroll.png']]){
  const original=baseline.images.find(x=>x.file===kind+'/'+old);await p.click(`.tab[data-tab="${tab}"]`);if(mode)await p.click(`input[name="valuationMode"][value="${mode}"]`);await p.eval(`scrollTo(0,${original.scroll.y})`);await snap(name,tab+' fixed scroll','Same scrollY='+original.scroll.y);
 }
 }catch(e){manifest.errors.push({kind,error:e.stack});console.log('CAPTURE ERROR',kind,e.stack);}
 manifest.errors.push(...p.errors.map(error=>({kind,error})));await p.close();await save();
}
await b.close();console.log('DONE',phase,manifest.images.length,'errors',manifest.errors.length);
