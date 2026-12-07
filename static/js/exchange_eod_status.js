(()=>{
 if(!/^(\/watchlist|\/portfolio)/.test(location.pathname))return;
 const box=document.createElement('p');box.className='section-meta meta-line sync-meta';box.setAttribute('role','status');const heading=document.querySelector('.page-heading'),host=document.getElementById('watchUpdateStatus')||heading?.querySelector('.sync-meta-host'),actions=heading?.querySelector('.page-actions');if(host)host.append(box);
 let signature='';
 async function read(){try{
  const r=await StockApp.api('/api/eod/status');if(!r.enabled)return;box.replaceChildren();
  actions?.querySelector('.sync-refresh')?.remove();const btn=document.createElement('button');btn.type='button';btn.className='button secondary sync-refresh';btn.textContent='Cập nhật cuối phiên';btn.onclick=async()=>{btn.disabled=true;try{await StockApp.api('/api/eod/refresh',{method:'POST',body:'{}'});StockApp.toast('Đã đăng ký cập nhật ở backend.');}catch(e){StockApp.toast(e.message,true);}finally{btn.disabled=false;}};actions?.append(btn);
  const day=document.createElement('span');day.className='sync-schedule';day.textContent=r.market_day===false?' Thị trường nghỉ giao dịch hôm nay. ':r.market_day==null?' Chưa có lịch giao dịch đã xác minh cho ngày hiện tại. ':' HOSE '+r.schedule.HOSE+' · HNX/UPCoM '+r.schedule.HNX+' · Giờ Việt Nam. ';box.append(day);
  const states=Object.values(r.data||{});const count=document.createElement('span');count.className='sync-progress';count.textContent=states.length?' '+states.filter(x=>x.state==='complete').length+'/'+states.length+' mã đã cập nhật; các mã còn lại giữ trạng thái riêng.':'';box.append(count);
  document.querySelectorAll('a.ticker-link').forEach(link=>{const code=link.dataset.symbol||decodeURIComponent(new URL(link.href,location.origin).pathname.split('/').pop()),x=r.data?.[code];if(!x)return;const cell=document.getElementById('watch-eod-'+code)||link.closest('td');if(!cell)return;let note=cell.querySelector('.exchange-eod-row-status');if(!note){note=document.createElement('small');note.className='section-meta exchange-eod-row-status';cell.append(note);}note.textContent=x.message+(x.attempted_at?' · Thử lúc '+new Date(x.attempted_at).toLocaleString('vi-VN'):'');});
  const next=JSON.stringify(Object.entries(r.data||{}).map(([code,x])=>[code,x.data_date,x.attempted_at,x.state]));
  if(next!==signature){const refresh=states.some(x=>x.data_date);signature=next;if(refresh){window.dispatchEvent(new Event('exchange-eod-data'));setTimeout(read,700);}}
 }catch(_){box.textContent='Chưa đọc được trạng thái cập nhật cuối phiên.';}}
 read();setTimeout(read,700);const timer=setInterval(read,15000);addEventListener('pagehide',()=>clearInterval(timer));
})();
