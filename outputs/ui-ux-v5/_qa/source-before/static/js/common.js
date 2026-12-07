window.StockApp = {
  async api(url, options={}) {
    const opts = {...options};
    opts.headers = {'Content-Type':'application/json', ...(opts.headers||{})};
    const res = await fetch(url, opts);
    let payload = {};
    try { payload = await res.json(); } catch (_) {}
    if (!res.ok && res.status !== 207 && res.status !== 409) {const error=new Error(payload.error || `HTTP ${res.status}`);error.status=res.status;error.reason=payload.reason;throw error;}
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


// Presentation only: never infer a rule action from the storage default WATCH.
Object.assign(StockApp, {
 signalInfo(record={}) {
  const p=record.payload && typeof record.payload==='object'?record.payload:record;
  const explicit=p.system_action||p.action;
  const status=p.signal_status||record.signal_status;
  const none={status:'no_trigger',action:null,label:'Không có tín hiệu kích hoạt',reason:'Bộ quy tắc đã chạy, không có điều kiện kích hoạt.'};
  if(status==='no_trigger')return none;
  if(status==='failed'||status==='error'||(p.success===false&&p.error))return {status:'failed',action:null,label:'Sinh tín hiệu gặp lỗi',reason:p.error||'Lần chạy bộ quy tắc gặp lỗi.'};
  if(status==='incomplete'||(p.success===false))return {status:'incomplete',action:null,label:'Chưa đủ dữ liệu sinh tín hiệu',reason:'Bộ quy tắc chưa hoàn tất với dữ liệu hợp lệ.'};
  if(status==='not_run'||status==='analysis_required')return {status:'not_run',action:null,label:'Chưa chạy bộ quy tắc',reason:'Chưa có kết quả bộ quy tắc cho phiên này.'};
  if(explicit&&(p.success===true||status==='complete'))return {status:'complete',action:explicit,label:(this.actionInfo?.(explicit)||[explicit])[0],reason:null};
  if(p.success===true&&Array.isArray(p.signals)&&p.signals.length===0)return none;
  return {status:'unknown',action:null,label:'Chưa xác minh trạng thái tín hiệu',reason:'Bản ghi thiếu trạng thái hoàn tất hoặc hành động của bộ quy tắc.'};
 },
 fundamentalAssessment(f={},scoring={}) {
  const current=Object.prototype.hasOwnProperty.call(scoring.components||{},'fundamental');
  const component=current?(scoring.components.fundamental||{}):(f.score||{});
  const raw=component.score;
  const score=raw===null||raw===undefined||raw===''||component.available===false?null:(Number.isFinite(Number(raw))?Number(raw):null);
  const source=current?'scoring.components.fundamental':'fundamental.score (bộ điểm cũ)';
  if(score===null)return {score:null,source,summary:'Chưa đủ dữ liệu để đánh giá điểm cơ bản.'};
  if(!current)return {score,source,summary:(component.summary_vi||`Điểm cơ bản ${this.num(score,1)}/100.`)+' Nguồn: bộ điểm cũ của bản đã lưu.'};
  const details=[...(component.reasons||[]),...(component.warnings||[])].filter((v,i,a)=>v&&a.indexOf(v)===i);
  const partial=f.bank_metrics?.partial_assessment?' Đánh giá một phần — còn thiếu chỉ tiêu ngân hàng.':'';
  return {score,source,summary:`Điểm cơ bản ${this.num(score,1)}/100.${partial}`+(details.length?' '+details.join('; ')+'.':'')};
 }
});
