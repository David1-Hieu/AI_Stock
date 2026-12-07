/* RSS presentation only. Existing API, scheduler and sentiment pipeline are unchanged. */
(()=>{
 const link=(url,label)=>{try{const u=new URL(url);if(!['https:','http:'].includes(u.protocol))return null;const a=document.createElement('a');a.href=u.href;a.textContent=label;a.target='_blank';a.rel='noopener noreferrer';return a;}catch(_){return null;}};
 StockApp.renderSources=(parent,sources)=>{const list=document.createElement('ul');sources.forEach(s=>{const a=link(s.url,[s.source,s.title].filter(Boolean).join(' · '));if(a){const li=document.createElement('li');li.append(a);list.append(li);}});if(list.children.length){const title=document.createElement('strong');title.textContent='Nguồn tham khảo';parent.append(title,list);}};
 StockApp.newsCard=(item,{onAskAI,compact=false}={})=>{
  const card=document.createElement('article');card.className='news-card'+(compact?' compact-news':'');
  const heading=document.createElement('h3'),title=link(item.original_url||item.url,item.title||'Chưa có tiêu đề');if(title){title.className='news-title';heading.append(title);}else heading.textContent=item.title||'Chưa có tiêu đề';
  const meta=document.createElement('p');meta.className='news-meta';meta.textContent=[(item.symbols||[item.symbol]).filter(Boolean).join(', '),item.source,item.published_at?new Date(item.published_at).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):''].filter(Boolean).join(' · ');
  const sentiment=document.createElement('span');sentiment.className='status-pill '+({positive:'positive',negative:'negative'}[item.label||item.sentiment]||'');sentiment.textContent=({positive:'Tích cực',neutral:'Trung tính',negative:'Tiêu cực'})[item.label||item.sentiment]||'Chưa phân loại';meta.append(' ',sentiment);card.append(heading,meta);
  if(compact)return card;
  if(item.summary){const summary=document.createElement('p');summary.className='news-summary';summary.textContent=item.summary;card.append(summary);if(item.summary.length>180){summary.classList.add('is-collapsed');const more=document.createElement('button');more.type='button';more.className='news-description-toggle';more.textContent='Đọc thêm mô tả';more.setAttribute('aria-expanded','false');more.onclick=()=>{const expanded=more.getAttribute('aria-expanded')!=='true';more.setAttribute('aria-expanded',String(expanded));summary.classList.toggle('is-collapsed',!expanded);more.textContent=expanded?'Thu gọn mô tả':'Đọc thêm mô tả';};card.append(more);}}
  const actions=document.createElement('div');actions.className='news-actions';const a=link(item.original_url||item.url,'Đọc bài gốc');if(a)actions.append(a);
  const articleId=item.news_id||item.id;
  if(articleId)for(const [label,action] of [['Tóm tắt','summary'],['Hỏi về bài này','ask']]){const btn=document.createElement('button');btn.className='button secondary';btn.textContent=label;btn.addEventListener('click',()=>document.dispatchEvent(new CustomEvent('stock:read-article',{detail:{article_id:Number(articleId),title:item.title,source:item.source,action}})));actions.append(btn);}card.append(actions);
  const details=document.createElement('details');details.className='news-sentiment-details';const summary=document.createElement('summary');summary.textContent='Chi tiết cảm xúc';details.append(summary);
  const severity=document.createElement('p');severity.className='news-severity';severity.textContent=item.impact_score==null?'Chưa đánh giá tác động':`Điểm tác động cảm xúc ${StockApp.num(item.impact_score,1)} · ${item.severity}`;details.append(severity);
  if(item.label){const p=document.createElement('p');p.className='news-probabilities';p.textContent=`Tích cực ${StockApp.num(item.positive_prob*100,1)}% · Trung tính ${StockApp.num(item.neutral_prob*100,1)}% · Tiêu cực ${StockApp.num(item.negative_prob*100,1)}%`;details.append(p);}
  if(item.provenance?.length){const p=document.createElement('p');p.textContent='Cũng được đăng bởi: '+item.provenance.map(x=>x.source).join(', ');details.append(p);}
  if(item.possible_duplicate_of){const p=document.createElement('p');p.textContent='Có bài cùng tiêu đề; giữ riêng vì chưa đủ căn cứ gộp.';details.append(p);}
  card.append(details);return card;
 };
})();
(()=>{
 const root=document.getElementById('newsMonitor');if(!root)return;const preview=root.dataset.preview==='true';
 const $=id=>document.getElementById(id),status=$('newsStatus'),cards=$('portfolioNews'),distribution=$('newsDistribution'),alerts=$('newsAlerts'),button=$('refreshPortfolioNews');
 const filters={symbol:$('newsFilterSymbol'),source:$('newsFilterSource'),days:$('newsFilterTime'),label:$('newsFilterLabel')};let latest=null,loading=false,refreshing=false;
 const date=value=>value?new Date(value).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):'Chưa có';
 function options(select,values,label){if(!select)return;const current=select.value;select.replaceChildren(new Option(label,''));[...new Set(values.filter(Boolean))].sort().forEach(x=>select.add(new Option(x,x)));select.value=[...select.options].some(x=>x.value===current)?current:'';}
 function render(){
  const r=latest;if(!r)return;
  const rows=(r.data||[]).filter(item=>(!filters.symbol?.value||(item.symbols||[item.symbol]).includes(filters.symbol.value))&&(!filters.source?.value||item.source===filters.source.value||(item.provenance||[]).some(p=>p.source===filters.source.value))&&(!filters.label?.value||(item.label||'unclassified')===filters.label.value)&&(filters.days?.value==='all'||!filters.days?.value||(Date.now()-Date.parse(item.published_at))<=Number(filters.days.value)*86400000));
  cards.replaceChildren();distribution?.replaceChildren();
  if(distribution)for(const [text,key] of [['Tích cực','positive'],['Trung tính','neutral'],['Tiêu cực','negative'],['Chưa phân loại','unclassified']]){const span=document.createElement('span');span.className='distribution-item '+key;span.textContent=text+': '+rows.filter(x=>(x.label||'unclassified')===key).length;distribution.append(span);}
  for(const item of preview?rows.slice(0,2):rows)cards.append(StockApp.newsCard(item,{compact:preview,onAskAI:ctx=>document.dispatchEvent(new CustomEvent('stock:ask-news',{detail:{...ctx,title:item.title}}))}));
  if(!rows.length){const empty=document.createElement('p');empty.className='empty-state';empty.textContent=(r.total||0)?'Không có tin phù hợp bộ lọc.':'Chưa có tin liên quan vị thế đang nắm giữ. Tin đã lưu sẽ được đối chiếu khi thêm mã.';cards.append(empty);}
  if($('newsFilterCount'))$('newsFilterCount').textContent=`${rows.length} / ${(r.data||[]).length} tin liên quan danh mục`;
  if($('newsActiveFilters'))$('newsActiveFilters').textContent=Object.entries(filters).filter(([key,el])=>el?.value&&!(key==='days'&&el.value==='all')).map(([,el])=>el.selectedOptions[0]?.textContent).filter(Boolean).join(' · ')||'Tất cả tin';
 }
 async function load(){
  if(loading)return;loading=true;
  try{const r=await StockApp.api('/api/portfolio/news');latest=r;
   options(filters.symbol,[...(r.holding_symbols||[]),...(r.data||[]).flatMap(x=>x.symbols||[x.symbol])],'Tất cả mã');options(filters.source,[...(r.sources||[]).filter(x=>x.enabled).map(x=>x.label),...(r.data||[]).flatMap(x=>[x.source,...(x.provenance||[]).map(p=>p.source)])],'Tất cả nguồn');
   const modelIssue=!r.sentiment_status?.available&&!r.sentiment_status?.cached_results&&r.sentiment_status?.reason!=='not_loaded';
   const message=r.collection_running?'Đang cập nhật; vẫn đọc được tin đã lưu.':!r.available?'Nguồn RSS lỗi; đang hiển thị tin đã lưu.':r.partial?'Một số nguồn lỗi; vẫn hiển thị tin đã lưu.':modelIssue?'Mô hình cảm xúc chưa sẵn sàng; tin chưa xử lý vẫn hiển thị.':'';
   status.textContent=(message?message+' ':'')+'Cập nhật thành công: '+date(r.last_success_at);status.classList.toggle('news-warning',!r.available||r.partial||modelIssue);
   if($('newsTotal'))$('newsTotal').textContent=`${r.total??(r.data||[]).length} tin danh mục · Kho RSS: ${r.catalog_total??r.total??0} tin`;
   if($('newsSchedule'))$('newsSchedule').textContent=r.scheduler?.enabled?`Tự động mỗi ${Math.round((r.scheduler.interval_seconds||900)/60)} phút · Lượt tới: ${date(r.scheduler.next_run_at)}`:'Tự động thu thập chưa chạy hoặc đã tắt';
   const sources=$('newsSourceStatus');if(sources){sources.replaceChildren();for(const feed of r.feeds||[]){const p=document.createElement('p');p.className='news-source-line';p.textContent=`${feed.source||feed.feed_id}: ${feed.available===true?(feed.not_modified?'Không đổi (HTTP 304)':`${feed.fetched||0} bài`):feed.reason||'Chưa thu thập'} · ${date(feed.last_success_at)}`;sources.append(p);}for(const source of r.sources||[]){if(source.enabled)continue;const p=document.createElement('p');p.className='news-source-line';p.textContent=`${source.label}: chưa bật. ${source.terms_note||''}`;sources.append(p);}}
   const run=r.collection_runs?.[0];if($('newsLastRun'))$('newsLastRun').textContent=run?`Lượt gần nhất: ${run.trigger==='scheduler'?'Tự động':'Thủ công'} · ${run.status} · ${date(run.finished_at||run.started_at)} · ${run.result?.elapsed_seconds??'—'} giây`:'';
   if(alerts){alerts.replaceChildren();for(const item of r.alerts||[]){if(item.is_read)continue;const line=document.createElement('p');line.textContent=`${item.symbol} · ${item.severity} · ${item.message} `;const btn=document.createElement('button');btn.className='button secondary';btn.textContent='Đánh dấu đã đọc';btn.onclick=async()=>{try{await StockApp.api(`/api/news/alerts/${item.id}/read`,{method:'POST'});await load();}catch(e){StockApp.toast('Không cập nhật được cảnh báo.',true);}};line.append(btn);alerts.append(line);}}
   if(button)button.disabled=refreshing||Boolean(r.collection_running);render();
  }catch(e){status.textContent='Không đọc được kho tin. Vui lòng thử lại.';status.classList.add('news-warning');}finally{loading=false;}
 }
 if(button)button.onclick=async()=>{if(refreshing)return;refreshing=true;button.disabled=true;const result=$('newsRefreshResult');result.hidden=false;result.textContent='Đang thu thập RSS và phân tích tin liên quan…';try{const r=await StockApp.api('/api/portfolio/news/refresh',{method:'POST',body:'{}'});result.textContent=r.busy?'Một lượt cập nhật đang chạy; không tạo lượt trùng.':!r.available?'Nguồn tin hiện lỗi; tin cũ được giữ lại.':`Đã tải ${r.fetched||0} mục · ${r.catalog_new||0} tin mới · ${r.url_duplicates||0} URL đã có · ${r.cross_source_duplicates||0} bài trùng giữa nguồn · ${r.matched||0} tin liên quan · ${r.analyzed||0} tiêu đề phân loại mới · ${r.elapsed_seconds??'—'} giây.`;}catch(e){result.textContent='Không cập nhật được tin. Bạn có thể thử lại.';}finally{refreshing=false;button.disabled=false;await load();}};
 if($('newsFilters'))$('newsFilters').open=false;
 $('resetNewsFilters')?.addEventListener('click',()=>{for(const [key,el] of Object.entries(filters))if(el)el.value=key==='days'?'all':'';render();});
 Object.values(filters).forEach(x=>x?.addEventListener('change',render));document.addEventListener('stock:portfolio-changed',load);
 const timer=setInterval(()=>{if(!document.hidden)load();},10000);addEventListener('pagehide',()=>clearInterval(timer));load();
})();
