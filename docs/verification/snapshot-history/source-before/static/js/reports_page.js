(()=>{
 const A=StockApp,E=A.escape,el=document.getElementById('reportList'),more=document.getElementById('moreReports');let rows=[],shown=10;
 function render(){
  el.className='report-list';el.removeAttribute('aria-busy');
  el.innerHTML=rows.slice(0,shown).map(x=>{const p=x.payload||{},reason=(p.risks||[])[0]||(p.signals||[])[0]||'Chưa có diễn giải bổ sung.';return `<article class="report-row">
   <div class="report-summary"><a class="ticker-link" href="/analysis/${encodeURIComponent(x.symbol)}">${E(x.symbol)}</a><div class="report-action">${A.badge(p.system_action||x.action)}</div><p class="report-reason">${E(reason)}</p><time>${A.formatDate(x.analysis_date)}</time><a class="report-open" href="/analysis/${encodeURIComponent(x.symbol)}">Mở phân tích</a></div>
   <details class="report-detail"><summary>Chi tiết tín hiệu</summary><div class="report-detail-body"><div class="data-grid"><div class="data-cell"><span>Biến động 5 phiên</span><strong>${A.pct(p.return_5d)}</strong></div><div class="data-cell"><span>RS / VNINDEX</span><strong>${A.pct(p.relative_strength_vnindex)}</strong></div><div class="data-cell"><span>Độ tin cậy</span><strong>${E(({HIGH:'Cao',MEDIUM:'Trung bình',LOW:'Thấp'})[x.confidence]||'Chưa có')}</strong></div></div><div class="report-evidence"><div><h3>Cơ sở tín hiệu</h3><ul>${(p.signals?.length?p.signals:['Chưa có tín hiệu bổ sung.']).map(t=>`<li>${E(t)}</li>`).join('')}</ul></div><div><h3>Rủi ro</h3><ul>${(p.risks?.length?p.risks:['Chưa có rủi ro được ghi nhận.']).map(t=>`<li>${E(t)}</li>`).join('')}</ul></div></div><p class="context-note">Quy tắc hệ thống · Ngày ghi nhận ${A.formatDate(x.analysis_date)}</p></div></details>
  </article>`;}).join('');
  document.getElementById('reportCount').textContent=`${Math.min(shown,rows.length)} / ${rows.length} tín hiệu đã lưu`;more.hidden=shown>=rows.length;
 }
 async function load(){A.loading(el);try{const r=await A.api('/api/recommendations/latest');if(!r.success)throw Error('reports');rows=r.data||[];if(!rows.length){document.getElementById('reportCount').textContent='0 tín hiệu';more.hidden=true;return A.empty(el,'Chưa có báo cáo được lưu','Thêm cổ phiếu theo dõi và cập nhật cuối phiên.','/watchlist','Mở danh sách theo dõi');}render();}catch(e){A.failure(el,load);}}
 more.onclick=()=>{shown+=10;render();};load();
})();
