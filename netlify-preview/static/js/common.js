window.StockApp = {
  async api(url, options={}) {
    const opts = {...options};
    opts.headers = {'Content-Type':'application/json', ...(opts.headers||{})};
    const res = await fetch(url, opts);
    let payload = {};
    try { payload = await res.json(); } catch (_) {}
    if (!res.ok && res.status !== 207 && res.status !== 409) throw new Error(payload.error || `HTTP ${res.status}`);
    return payload;
  },
  num(value, digits=2) { const n=(value===null||value===undefined||value==='')?NaN:Number(value); return Number.isFinite(n) ? n.toLocaleString('vi-VN',{maximumFractionDigits:digits}) : '—'; },
  pct(value) { const n=(value===null||value===undefined||value==='')?NaN:Number(value); return Number.isFinite(n) ? `${n>=0?'+':''}${n.toLocaleString('vi-VN',{minimumFractionDigits:2,maximumFractionDigits:2})}%` : '—'; },
  toast(message, error=false) { const el=document.getElementById('toast'); if(!el)return; el.textContent=message; el.className=`toast${error?' error':''}`; el.hidden=false; setTimeout(()=>el.hidden=true,3200); },
  escape(value) { const div=document.createElement('div'); div.textContent=String(value ?? ''); return div.innerHTML; },
};

Object.assign(StockApp,{
 formatNumber(value,digits=2){return this.num(value,digits);},formatPercent(value){return this.pct(value);},
 formatCurrency(value){return value==null?'—':this.num(value)+' (đơn vị giá nguồn)';},
 formatScore(value){return value==null?'—':this.num(value,1)+'/100';},
 formatDate(value){if(!value)return '—';const d=new Date(value);return Number.isNaN(d.getTime())?'—':d.toLocaleDateString('vi-VN');},
 portfolioTotals(rows){const valid=v=>v!==null&&v!==undefined&&Number.isFinite(Number(v));const complete=rows.every(x=>valid(x.market_value)&&valid(x.quantity)&&valid(x.avg_cost));const cost=rows.reduce((s,x)=>s+Number(x.quantity)*Number(x.avg_cost),0);const value=complete?rows.reduce((s,x)=>s+Number(x.market_value),0):null;return {cost,value,pnl:value===null?null:value-cost,count:rows.length,complete};}
});
