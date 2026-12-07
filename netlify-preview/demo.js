/* Local static-preview adapter. Never contacts Flask/FHSC/Ollama. */
(()=>{
 const D=window.AI_STOCK_DEMO,copy=x=>JSON.parse(JSON.stringify(x));
 const namespace='ai-stock-netlify-demo-v1';
 let state={watch:['ACB','HPG'],holdings:[{symbol:'ACB',quantity:100,avg_cost:20}]};
 try{const saved=JSON.parse(localStorage.getItem(namespace));if(saved&&Array.isArray(saved.watch)&&Array.isArray(saved.holdings))state=saved;}catch(_){}
 const save=()=>{try{localStorage.setItem(namespace,JSON.stringify(state));}catch(_){}};
 const notes='Bản demo tĩnh: không kết nối backend, FHSC, Ollama hoặc PhoBERT.';
 const symbolFromPath=()=>{const match=location.pathname.match(/^\/analysis\/([A-Za-z]{3})\/?$/);return match?match[1].toUpperCase():'';};
 window.DEMO_SYMBOL=symbolFromPath();
 const stock=symbol=>D.analysis[symbol];
 const row=symbol=>{const d=stock(symbol),s=d?.scoring||{},c=s.components||{};return {symbol,final_score:s.final_score??null,fundamental_score:c.fundamental?.score??null,valuation_score:c.valuation?.score??null,technical_score:c.technical?.score??null,risk_score:c.risk?.score??null,grade:s.grade||'',eligible:s.eligible??false,...(!d?{error:'Bản demo chỉ có dữ liệu phân tích ACB và HPG.'}:{})};};
 const rows=()=>['ACB','HPG'].map((s,i)=>({...row(s),rank:i+1}));
 const recommendations=()=>['ACB','HPG'].map(symbol=>({symbol,analysis_date:stock(symbol).technical.last_date,confidence:'LOW',payload:{system_action:'WATCH',signals:['Mẫu trình bày tín hiệu, không phải khuyến nghị đầu tư.'],risks:[],return_5d:null,relative_strength_vnindex:null}}));
 const holdings=()=>state.holdings.map(x=>{const price=stock(x.symbol)?.technical?.last_price??null;return {...x,current_price:price,market_value:price==null?null:x.quantity*price,pl_percent:price==null||!x.avg_cost?null:(price-x.avg_cost)/x.avg_cost*100};});
 const watch=()=>state.watch.map(symbol=>{const d=stock(symbol);return {symbol,added_at:'2026-11-20',latest_snapshot:d?{trade_date:d.technical.last_date,close:d.technical.last_price,final_score:d.scoring.final_score,grade:d.scoring.grade}:null,latest_recommendation:null,five_day_analysis:{}};});
 const json=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}});
 const unavailable=()=>json({success:false,error:notes},501);
 window.fetch=async(input,options={})=>{
  const u=new URL(typeof input==='string'?input:input.url,location.href),path=u.pathname,method=String(options.method||'GET').toUpperCase();
  if(!path.startsWith('/api/'))return json({error:'Static preview only'},404);
  if(options.signal?.aborted)throw new DOMException('Aborted','AbortError');
  let body={};try{body=JSON.parse(options.body||'{}');}catch(_){}
  if(path==='/api/agent/status')return json({online:false,demo:true});
  if(path==='/api/dashboard/summary')return json({success:true,benchmarks:D.benchmarks,watchlist_count:state.watch.length,portfolio_count:state.holdings.length,top_stocks:rows(),recent_recommendations:recommendations(),screening_generated_at:'2026-11-20T16:00:00+07:00'});
  if(path==='/api/monitor/VNINDEX/history')return json(D.history);
  if(path==='/api/monitor/run')return unavailable();
  if(path==='/api/screener/latest'||path==='/api/screener/run')return json({success:true,source:'static_demo',generated_at:'2026-11-20T16:00:00+07:00',data:path.endsWith('/run')&&body.symbols?String(body.symbols).split(',').map((s,i)=>({...row(s.trim().toUpperCase()),rank:i+1})):rows()});
  if(path.startsWith('/api/analysis-data/')){
   const sym=path.split('/').pop().toUpperCase(),d=stock(sym);
   if(!d)return json({success:false,symbol:sym,errors:{technical:'Demo chỉ có dữ liệu ACB và HPG.',fundamental:'Demo chỉ có dữ liệu ACB và HPG.'}});
   const result=copy(d);if(u.searchParams.get('scope')==='technical'){result.scope='technical';result.fundamental=null;result.scoring=null;}else result.scope='full';return json(result);
  }
  if(path==='/api/portfolio/overview')return json({llm_overview:notes+' Danh mục này là vị thế giả lập, chỉ lưu trên trình duyệt của bạn.'});
  if(path==='/api/portfolio/risk')return json({data:state.holdings.map(x=>({symbol:x.symbol,available:false}))});
  if(path==='/api/portfolio/news')return json({available:true,sentiment_status:{available:false},data:[],alerts:[],distribution:{}});
  if(path==='/api/portfolio/news/refresh')return unavailable();
  if(path==='/api/portfolio'){
   if(method==='POST'){if(!/^[A-Z]{3}$/.test(body.symbol)||!(body.quantity>0)||!(body.avg_cost>0))return json({success:false,error:'Kiểm tra mã, số lượng và giá vốn.'},400);state.holdings=state.holdings.filter(x=>x.symbol!==body.symbol);state.holdings.push({symbol:body.symbol,quantity:body.quantity,avg_cost:body.avg_cost});save();}
   return json({success:true,data:holdings()});
  }
  if(path.startsWith('/api/portfolio/')&&method==='DELETE'){state.holdings=state.holdings.filter(x=>x.symbol!==path.split('/').pop());save();return json({success:true});}
  if(path==='/api/watchlist'){
   if(method==='POST'){if(!/^[A-Z]{3}$/.test(body.symbol||''))return json({success:false,error:'Mã gồm 3 chữ cái.'},400);state.watch=[...new Set([...state.watch,body.symbol])];save();}return json({success:true,data:watch()});
  }
  if(path.startsWith('/api/watchlist/')&&method==='DELETE'){state.watch=state.watch.filter(s=>s!==path.split('/').pop());save();return json({success:true});}
  if(path==='/api/recommendations/latest')return json({success:true,data:recommendations()});
  if(path==='/api/chat')return json({success:true,answer:notes+' Bạn có thể xem Tổng quan, chạy bộ lọc mẫu và mở phân tích ACB hoặc HPG. Không có suy luận AI thật trong bản demo này.',sources:[]});
  if(path.startsWith('/api/analysis/'))return json({comprehensive_analysis:notes+' Các tỷ số hiển thị lấy từ dữ liệu đối chiếu đã lưu, không phải nhận định AI mới.'});
  if(path==='/api/ai/sentiment/predict')return unavailable();
  return unavailable();
 };
 document.addEventListener('DOMContentLoaded',()=>{
  const symbol=window.DEMO_SYMBOL;
  if(symbol){const h=document.querySelector('.analysis-identity h1');if(h&&!h.querySelector('.analysis-symbol-title')){const s=document.createElement('span');s.className='analysis-symbol-title';s.textContent=symbol;h.append(s);}const input=document.getElementById('analysisSymbolInput');if(input)input.value=symbol;}
  document.querySelectorAll('[data-ollama-status]').forEach(el=>el.textContent='Demo tĩnh · AI chưa kết nối');
 });
 document.addEventListener('click',event=>{
  const target=event.target.closest('#runMonitor,#refreshPortfolioNews');
  if(target){event.preventDefault();event.stopImmediatePropagation();window.StockApp?.toast('Demo tĩnh: không thu thập giá hoặc tin mới.',false);}
 },true);
})();
