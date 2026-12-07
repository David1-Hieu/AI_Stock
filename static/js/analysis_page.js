(()=>{
  const symbol = String(window.CURRENT_SYMBOL || '').trim().toUpperCase();
  let latestBundle = null;
  let fullLoading = false;
  let priceLoading = false;
  let financeNeedsRetry = false;
  let disposed = false;
  let requestSequence = 0;
  let activeController = null;
  let currentJobId=null,pollTimer=null,jobRevision=null,chatContextId=null;
  let chartDays=Math.max(30,Math.min(Number(new URLSearchParams(location.search).get("chart_days"))||90,240));
  const STORE="ai-stock.analysis.v1";
  const readMemory=()=>{try{return JSON.parse(localStorage.getItem(STORE)||"{}");}catch(_){return {};}};
  const remembered=readMemory().views?.[symbol]||{};
  const validTabs=["overview","technical","fundamental","monitor","ai"];
  function remember(next=symbol,days=chartDays){try{const memory=readMemory();memory.last={symbol:next,chart_days:days,job:next===symbol?(currentJobId||new URLSearchParams(location.search).get("job")||null):null};if(next===symbol){memory.views||={};memory.views[symbol]={tab:document.querySelector(".tab.active")?.dataset.tab||"overview",valuationMode,valuationPeriods,job:currentJobId||memory.views[symbol]?.job||null};}localStorage.setItem(STORE,JSON.stringify(memory));}catch(_){}}
  window.addEventListener("focus",()=>{if(symbol)remember();});
  window.addEventListener('pagehide',()=>{disposed=true;requestSequence++;clearTimeout(pollTimer);activeController?.abort();});
  const $ = (id) => document.getElementById(id);
  const esc = (v) => StockApp.escape(v ?? '—');
  const num = (v, digits=2) => {
    if (v === null || v === undefined || v === '' || Number.isNaN(Number(v))) return 'N/A';
    return Number(v).toLocaleString('vi-VN', {minimumFractionDigits: digits, maximumFractionDigits: digits});
  };
  const money = (v, formatted) => {
    // Localize the numeric prefix only; retain the source's scale and unit.
    if(formatted)return String(formatted).replace(/^(-?\d+(?:,\d{3})*)(\.\d+)?(?=\s|$)/,(_,whole,fraction='')=>num(Number(whole.replaceAll(',','')+fraction),fraction?fraction.length-1:0));
    return v === null || v === undefined ? 'N/A' : Number(v).toLocaleString('vi-VN');
  };
  const pct = (v, digits=1) => v === null || v === undefined ? 'N/A' : `${num(v,digits)}%`;
  const pill = (text, tone='') => `<span class="analysis-pill ${tone}">${esc(text)}</span>`;
  const scoreTone = (v) => Number(v) >= 80 ? 'good' : Number(v) >= 60 ? 'warn' : Number(v) > 0 ? 'bad' : '';
  const trendTone = (v) => {
    const x=String(v||'').toUpperCase();
    return x.includes('TĂNG') || x.includes('UP') || x.includes('BULL') ? 'good' : x.includes('GIẢM') || x.includes('DOWN') || x.includes('BEAR') ? 'bad' : 'warn';
  };


  function renderSessionChange(t){
    const change=t.session_change||{};
    const fields=['delta','delta_pct','previous_close','close'];
    const units={thousand_vnd:['nghìn đồng/cp',1000],vnd:['đồng/cp',1],VND:['đồng/cp',1],point:['điểm',1]};
    const unit=units[t.price_unit];
    const valid=change.available===true&&change.symbol===symbol&&change.date===t.last_date&&change.price_unit===t.price_unit&&change.previous_date&&change.previous_date<change.date&&unit&&fields.every(k=>change[k]!==null&&change[k]!==undefined&&Number.isFinite(Number(change[k])));
    if(!valid)return '<div class="session-change unavailable"><strong>Chưa đủ dữ liệu</strong><small>Chưa có cặp đóng cửa hai phiên cùng mã, đơn vị và ngày phù hợp</small></div>';
    // One unrounded delta controls the word, arrow, sign and color.
    const delta=Number(change.delta),up=delta>0,down=delta<0;
    const tone=up?'good':down?'bad':'flat',arrow=up?'↑':down?'↓':'→',label=up?'TĂNG':down?'GIẢM':'ĐI NGANG',sign=up?'+':down?'-':'';
    const amount=delta*unit[1],amountUnit=t.price_unit==='point'?'điểm':'đồng/cp';
    return `<div class="session-change ${tone}" data-direction="${up?'up':down?'down':'flat'}" data-basis="previous_session_close"><strong><span aria-hidden="true">${arrow}</span> ${label} ${sign}${num(Math.abs(amount),t.price_unit==='point'?2:0)} ${amountUnit} (${sign}${num(Math.abs(Number(change.delta_pct)),2)}%)</strong><small>So với đóng cửa ${esc(StockApp.formatDate(change.previous_date))}: ${num(change.previous_close,2)} ${unit[0]}</small></div>`;
  }
  function renderQuote(t){
    const unit={thousand_vnd:'nghìn đồng/cp',vnd:'đồng/cp',VND:'đồng/cp',point:'điểm'}[t.price_unit]||'Đơn vị chưa xác minh';
    return `<strong class="instrument-price">${num(t.last_price,2)}</strong><div class="instrument-session"><span>${esc(unit)}</span><time datetime="${esc(t.last_date||'')}">Phiên ${esc(t.last_date?StockApp.formatDate(t.last_date):'chưa có dữ liệu')}</time></div>${renderSessionChange(t)}`;
  }

  const tabs=document.querySelectorAll('.tab');
  if(symbol){
    const requested=location.hash.slice(1),selected=validTabs.includes(requested)?requested:validTabs.includes(remembered.tab)?remembered.tab:'overview';
    tabs.forEach(t=>t.classList.toggle('active',t.dataset.tab===selected));
    document.querySelectorAll('.tab-content').forEach(t=>t.classList.toggle('active',t.id==='tab-'+selected));
  }
  function syncTabAccessibility(){tabs.forEach(t=>{const active=t.classList.contains('active');t.setAttribute('role','tab');t.id=`analysis-tab-${t.dataset.tab}`;t.setAttribute('aria-selected',String(active));t.setAttribute('aria-controls',`tab-${t.dataset.tab}`);t.tabIndex=active?0:-1;const pane=$(`tab-${t.dataset.tab}`);pane?.setAttribute('role','tabpanel');pane?.setAttribute('aria-labelledby',t.id);});}
  syncTabAccessibility();
  tabs.forEach((t,index)=>t.addEventListener('keydown',e=>{let next;if(e.key==='ArrowRight')next=(index+1)%tabs.length;else if(e.key==='ArrowLeft')next=(index+tabs.length-1)%tabs.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=tabs.length-1;else return;e.preventDefault();tabs[next].click();tabs[next].focus();}));
  tabs.forEach(t=>t.addEventListener('click',()=>{
    tabs.forEach(x=>x.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(x=>x.classList.remove('active'));
    t.classList.add('active');
    $(`tab-${t.dataset.tab}`)?.classList.add('active');
    syncTabAccessibility();
    const url=new URL(location.href);url.hash=t.dataset.tab;history.replaceState(history.state,'',url);
    const bar=t.closest('.analysis-tabbar');if(bar){const left=t.offsetLeft-bar.offsetLeft;bar.scrollTo({left:Math.max(0,left-(bar.clientWidth-t.offsetWidth)/2),behavior:'auto'});}
    if(t.dataset.tab==='technical')revealChartEnd();
    remember();
  }));

  function setLoading(on){
    if ($('analysisLoading')) $('analysisLoading').hidden=!on;
    if ($('refreshAnalysis')) $('refreshAnalysis').disabled=on;
  }

  function status(message, error=false, success=false){
    const box=$('analysisStatus');
    if(!box) return;
    if(!message){ box.hidden=true; return; }
    box.hidden=false;
    box.className=`analysis-status ${error?'error':success?'success':''}`;
    box.textContent=message;
  }

  function metricCard(label,value,help='',tone=''){
    return `<article class="metric-card"><span>${esc(label)}</span><strong class="${tone}">${value}</strong><small>${esc(help)}</small></article>`;
  }

  function dataCell(label,value,extra=''){
    return `<div class="data-cell"><span>${esc(label)}</span><strong>${value}</strong>${extra?`<small>${esc(extra)}</small>`:''}</div>`;
  }

  function renderSignals(signals={}){
    const active=Object.entries(signals||{}).filter(([,v])=>v && v.active);
    if(!active.length) return '<div class="empty-state">Không có tín hiệu kỹ thuật đang kích hoạt ở phiên gần nhất.</div>';
    return `<div class="signal-grid">${active.map(([key,v])=>{
      const negative=/bearish|death|below|overbought/.test(key);
      const positive=/bullish|golden|above|oversold|volume/.test(key) && !negative;
      const tone=negative?'bad':positive?'good':'warn';
      return `<article class="signal-card ${tone}"><div class="signal-name">${esc(key.replaceAll('_',' ').toUpperCase())}</div><div class="signal-value">${v.value===null||v.value===undefined?'':num(v.value,2)}</div><p>${esc(v.description||'')}</p></article>`;
    }).join('')}</div>`;
  }

  // Display range only: retain all fetched OHLCV for local navigation; no provider request.
  let chartRange=matchMedia('(max-width:600px)').matches?'30':'all';
  function renderMiniChart(rows=[], meta={}){
    const available=rows.filter(r=>['open','high','low','close','volume'].every(k=>r[k]!=null && Number.isFinite(Number(r[k]))));
    const clean=chartRange==='all'?available:available.slice(-Number(chartRange));
    if(!clean.length)return '<div class="empty-state">Nguồn chưa trả nến và khối lượng hợp lệ.</div>';
    const frameWidth=Math.max(260,Math.min(960,($('scoreStrip')?.clientWidth||1000)-56));
    const w=Math.max(frameWidth,clean.length*(chartRange==='30'?6:7)+72),h=390,left=56,right=16,top=20,bottom=264,volumeTop=300,volumeBottom=362;
    const low=Math.min(...clean.map(r=>Number(r.low))),high=Math.max(...clean.map(r=>Number(r.high)));
    const span=(high-low)||1,min=low-span*.05,max=high+span*.05;
    const y=v=>bottom-(v-min)*(bottom-top)/(max-min),step=(w-left-right)/clean.length,bw=Math.max(1,step*.65);
    const maxVolume=Math.max(1,...clean.map(r=>Number(r.volume)));
    const bars=clean.map((r,i)=>{
      const x=left+step*(i+.5),color=Number(r.close)>=Number(r.open)?'#34d399':'#fb7185';
      const bodyTop=y(Math.max(r.open,r.close)),bodyHeight=Math.max(1,Math.abs(y(r.open)-y(r.close)));
      const vh=Number(r.volume)/maxVolume*(volumeBottom-volumeTop);
      const title=esc(`${symbol} · ${r.date} · O ${r.open} H ${r.high} L ${r.low} C ${r.close} · KL ${r.volume}`);
      return `<g class="ohlcv-candle"><title>${title}</title><line x1="${x}" x2="${x}" y1="${y(r.high)}" y2="${y(r.low)}" stroke="${color}"/><rect x="${x-bw/2}" y="${bodyTop}" width="${bw}" height="${bodyHeight}" fill="${color}"/></g><rect class="ohlcv-volume" x="${x-bw/2}" y="${volumeBottom-vh}" width="${bw}" height="${vh}" fill="${color}" opacity=".65"><title>${title}</title></rect>`;
    }).join('');
    const ticks=[0,.25,.5,.75,1].map(t=>{const value=min+t*(max-min),py=y(value);return `<line x1="${left}" x2="${w-right}" y1="${py}" y2="${py}" stroke="#334155"/><text x="${left-8}" y="${py+4}" text-anchor="end" fill="#94a3b8" font-size="12">${num(value,2)}</text>`;}).join('');
    return `<div class="analysis-chart-wrap"><div class="chart-meta"><div><strong>${esc(symbol)} · Nến ngày và khối lượng</strong><small>${esc(meta.market_source?String(meta.market_source).replace(/^vnstock6:/,'').toUpperCase():'Nguồn chưa xác định')} · Giá: nghìn đồng · Khối lượng: cổ phiếu</small></div><div class="chart-ranges" role="group" aria-label="Số phiên hiển thị từ dữ liệu đã tải">${['30','60','all'].map(n=>`<button type="button" data-chart-range="${n}" aria-pressed="${n===chartRange}">${n==='all'?'Tất cả':n+' phiên'}</button>`).join('')}</div></div><p class="chart-range-note">${esc(clean[0].date)} → ${esc(clean.at(-1).date)} · ${clean.length} phiên đã tải</p><div class="chart-scroll" tabindex="0" aria-label="Biểu đồ giá và khối lượng, cuộn ngang khi cần"><svg class="analysis-price-chart ohlcv-chart" style="height:auto;min-height:260px;width:100%;min-width:${w}px" viewBox="0 0 ${w} ${h}" role="img" aria-label="Nến ngày và khối lượng ${esc(symbol)}">${ticks}${bars}<text x="${left}" y="${volumeTop-8}" fill="#94a3b8" font-size="12">Khối lượng · tối đa ${num(maxVolume,0)}</text><text x="${left}" y="385" fill="#94a3b8" font-size="12">${esc(clean[0].date)}</text><text x="${w-right}" y="385" text-anchor="end" fill="#94a3b8" font-size="12">${esc(clean[clean.length-1].date)}</text></svg></div></div>`;
  }

  function revealChartEnd(){requestAnimationFrame(()=>{const el=document.querySelector('#tab-technical .chart-scroll');if(el)el.scrollLeft=el.scrollWidth;});}
  $('tab-technical').addEventListener('click',e=>{const button=e.target.closest('[data-chart-range]');if(!button||!latestBundle)return;chartRange=button.dataset.chartRange;const root=document.querySelector('#tab-technical .analysis-chart-wrap');if(root){root.outerHTML=renderMiniChart(latestBundle.chart||[],latestBundle.technical||{});revealChartEnd();}});
  function renderTechnical(t, chartRows){
    const i=t.indicators||{};
    return `
      <div class="analysis-section-head"><div><h2>Phân tích kỹ thuật</h2></div><div>${pill('Xu hướng kỹ thuật: '+({TĂNG:'Tăng',GIẢM:'Giảm',SIDEWAY:'Đi ngang'}[t.trend]||t.trend||'Chưa đủ dữ liệu'),trendTone(t.trend))}</div></div>
      ${renderMiniChart(chartRows,t)}
      <div class="data-grid analysis-kpi-grid">
        ${dataCell('Giá gần nhất', num(t.last_price,2))}
        ${dataCell('Ngày dữ liệu', esc(t.last_date||'N/A'))}
        ${dataCell('RSI (14)', num(i.rsi,2), i.rsi==null?'Chưa có dữ liệu RSI':Number(i.rsi)>70?'Vùng quá mua':Number(i.rsi)<30?'Vùng quá bán':'Vùng trung tính')}
        ${dataCell('MACD', num(i.macd,3))}
        ${dataCell('Đường tín hiệu MACD', num(i.macd_signal,3))}
        ${dataCell('Độ lệch MACD', num(i.macd_hist,3))}
      </div>
      <div class="analysis-two-col">
        <section class="analysis-subpanel">
          <h3>Xu hướng & đường trung bình</h3>
          <table class="analysis-table"><tbody>
            <tr><td>EMA20</td><td>${num(i.ema20,2)}</td></tr>
            <tr><td>EMA50</td><td>${num(i.ema50,2)}</td></tr>
            <tr><td>EMA200</td><td>${num(i.ema200,2)}</td></tr>
            <tr><td>Volume MA20</td><td>${num(i.volume_ma20,0)}</td></tr>
          </tbody></table>
        </section>
        <section class="analysis-subpanel">
          <h3>Bollinger Bands</h3>
          <table class="analysis-table"><tbody>
            <tr><td>Upper Band</td><td>${num(i.bb_upper,2)}</td></tr>
            <tr><td>Middle Band</td><td>${num(i.bb_mid,2)}</td></tr>
            <tr><td>Lower Band</td><td>${num(i.bb_lower,2)}</td></tr>
            <tr><td>Vị trí giá</td><td>${t.last_price!=null&&i.bb_upper!=null&&Number(t.last_price)>Number(i.bb_upper)?pill('Trên Upper','warn'):t.last_price!=null&&i.bb_lower!=null&&Number(t.last_price)<Number(i.bb_lower)?pill('Dưới Lower','warn'):pill('Trong dải','good')}</td></tr>
          </tbody></table>
        </section>
      </div>
      <section class="analysis-subpanel signal-section"><h3>Tín hiệu kích hoạt hiện tại</h3>${renderSignals(t.signals)}</section>`;
  }

  function bankMoney(v){
    if(v===null || v===undefined || v==='' || Number.isNaN(Number(v))) return 'N/A';
    const n=Number(v);
    const sign=n<0?'-':'';
    const a=Math.abs(n);
    if(a>=1e12) return `${sign}${num(a/1e12,2)} nghìn tỷ đ`;
    if(a>=1e9) return `${sign}${num(a/1e9,2)} tỷ đ`;
    if(a>=1e6) return `${sign}${num(a/1e6,2)} triệu đ`;
    return `${sign}${num(a,0)} đ`;
  }

  function renderBankIncomeTable(income=[]){
    if(!income.length) return '<div class="empty-state">Chưa lấy được dữ liệu kết quả kinh doanh ngân hàng.</div>';
    return `<div class="analysis-table-wrap">
      <table class="analysis-table wide">
        <thead>
          <tr>
            <th>Kỳ</th>
            <th>TOI</th>
            <th>Thu nhập lãi thuần</th>
            <th>LN trước dự phòng</th>
            <th>Dự phòng tín dụng</th>
            <th>LNTT</th>
            <th>LNST</th>
          </tr>
        </thead>
        <tbody>${income.map(r=>`<tr>
          <td>${esc(r.period)}</td>
          <td>${esc(bankMoney(r.toi))}</td>
          <td>${esc(bankMoney(r.nii))}</td>
          <td>${esc(bankMoney(r.pre_provision_profit))}</td>
          <td>${esc(bankMoney(r.provision_expense))}</td>
          <td>${esc(bankMoney(r.profit_before_tax))}</td>
          <td>${esc(bankMoney(r.profit_after_tax_parent ?? r.profit_after_tax_total))}</td>
        </tr>`).join('')}</tbody>
      </table>
      <p class="subtle compact">TOI = Tổng thu nhập hoạt động. Chi phí/dự phòng giữ nguyên dấu theo nguồn dữ liệu.</p>
    </div>`;
  }

  function renderIncomeTable(income=[]){
    if(!income.length) return '<div class="empty-state">Chưa lấy được dữ liệu kết quả kinh doanh.</div>';
    return `<div class="analysis-table-wrap"><table class="analysis-table wide"><thead><tr><th>Kỳ</th><th>Doanh thu</th><th>LN gộp</th><th>LN ròng</th><th>DT YoY</th><th>LN YoY</th></tr></thead><tbody>${income.map(r=>`<tr><td>${esc(r.period)}</td><td>${esc(money(r.revenue,r.revenue_formatted))}</td><td>${esc(money(r.gross_profit,r.gross_profit_formatted))}</td><td>${esc(money(r.net_income,r.net_income_formatted))}</td><td>${pct(r.revenue_growth_yoy)}</td><td>${pct(r.profit_growth_yoy)}</td></tr>`).join('')}</tbody></table></div>`;
  }

  function renderBankBalanceTable(rows=[]){
    if(!rows.length) return '<div class="empty-state">Chưa lấy được dữ liệu bảng cân đối ngân hàng.</div>';
    return `<div class="analysis-table-wrap">
      <table class="analysis-table wide">
        <thead>
          <tr>
            <th>Kỳ</th>
            <th>Tổng tài sản</th>
            <th>Cho vay KH</th>
            <th>Dự phòng cho vay</th>
            <th>Tiền gửi KH</th>
            <th>Tổng nợ phải trả</th>
            <th>Vốn chủ sở hữu</th>
            <th>CK đầu tư</th>
            <th>Liên ngân hàng</th>
            <th>Giấy tờ có giá</th>
          </tr>
        </thead>
        <tbody>${rows.map(r=>`<tr>
          <td>${esc(r.period)}</td>
          <td>${esc(bankMoney(r.total_assets))}</td>
          <td>${esc(bankMoney(r.customer_loans_gross))}</td>
          <td>${esc(bankMoney(r.loan_loss_allowance))}</td>
          <td>${esc(bankMoney(r.customer_deposits))}</td>
          <td>${esc(bankMoney(r.total_liabilities))}</td>
          <td>${esc(bankMoney(r.owners_equity))}</td>
          <td>${esc(bankMoney(r.investment_securities))}</td>
          <td>${esc(bankMoney(r.interbank_liabilities))}</td>
          <td>${esc(bankMoney(r.issued_papers))}</td>
        </tr>`).join('')}</tbody>
      </table>
      <p class="subtle compact">Cho vay KH dùng dư nợ gộp; dự phòng giữ nguyên dấu theo nguồn. Tiền gửi khách hàng là nguồn vốn huy động, không được diễn giải như nợ vay doanh nghiệp thông thường.</p>
    </div>`;
  }

  function renderBankCashFlowTable(rows=[]){
    if(!rows.length) return '<div class="empty-state">Chưa lấy được dữ liệu lưu chuyển tiền tệ ngân hàng.</div>';
    return `<div class="analysis-table-wrap">
      <table class="analysis-table wide">
        <thead>
          <tr>
            <th>Kỳ</th>
            <th>Dòng tiền HĐKD</th>
            <th>Dòng tiền HĐĐT</th>
            <th>Dòng tiền HĐTC</th>
            <th>Biến động tiền ròng</th>
            <th>Δ Cho vay KH</th>
            <th>Δ Tiền gửi KH</th>
          </tr>
        </thead>
        <tbody>${rows.map(r=>{
          const cff=r.financing_cash_flow_explicit ?? (r.financing_cash_flow_validated?r.financing_cash_flow:null);
          return `<tr>
            <td>${esc(r.period)}</td>
            <td>${esc(bankMoney(r.operating_cash_flow))}</td>
            <td>${esc(bankMoney(r.investing_cash_flow))}</td>
            <td>${esc(bankMoney(cff))}</td>
            <td>${esc(bankMoney(r.net_change_in_cash))}</td>
            <td>${esc(bankMoney(r.change_customer_loans))}</td>
            <td>${esc(bankMoney(r.change_customer_deposits))}</td>
          </tr>`;
        }).join('')}</tbody>
      </table>
      <p class="subtle compact">HĐTC dùng subtotal VAS khi nguồn trả rõ; candidate cũ chỉ dùng khi đối chiếu tiền đầu kỳ và cuối kỳ khớp. Không tính Free Cash Flow hay CFO/LNST cho ngân hàng.</p>
    </div>`;
  }

  let valuationMode=(new URLSearchParams(location.search).get('valuation_mode')||remembered.valuationMode)==='year'?'year':'quarter';
  const valuationPeriods={quarter:remembered.valuationPeriods?.quarter||null,year:remembered.valuationPeriods?.year||null};
  const linkedPeriod=new URLSearchParams(location.search).get('valuation_period');if(linkedPeriod)valuationPeriods[valuationMode]=linkedPeriod;
  function publishChatContext(){window.analysisChatContext={timeframe:"1D",analysis_context_id:chatContextId,job_id:currentJobId,symbol,price_date:latestBundle?.technical?.last_date,valuation_mode:valuationMode,valuation_period:valuationPeriods[valuationMode]};document.dispatchEvent(new CustomEvent("stock:analysis-context",{detail:window.analysisChatContext}));}
  publishChatContext();
  function renderValuation(f){
    const quarterly=valuationMode==='quarter';
    const rows=quarterly?(f.quarterly_valuation_ratios||[]):(f.ratios||[]).map(r=>({...r,period:r.year}));
    const record=rows.find(r=>String(r.period)===String(valuationPeriods[valuationMode]))||rows[0]||{};
    valuationPeriods[valuationMode]=record.period||null;
    const unavailable={value:null,reason:'Chưa đủ đầu vào tự tính cho kỳ đang xem.'};
    const display=record.display_valuation||{};
    const pe=display.pe||unavailable,pb=display.pb||unavailable,price=display.price||{};
    const ttm=display.eps_ttm||{...unavailable,label:'EPS TTM',kind:'unavailable'};
    const bvps=display.bvps||unavailable;
    const source=String(record.source||'Chưa xác định').replace(/^vnstock6:/,'');
    const sourceName=v=>String(v||'Chưa xác định').replace(/^vnstock6:/,'').toUpperCase();
    const peLabel=quarterly?(pe.label||'P/E TTM'):'P/E';
    const epsLabel=quarterly?(ttm.kind==='estimated'?'EPS TTM ước tính':'EPS TTM'):'EPS';
    const fetchFailures=Object.values(f.quarterly_valuation_status||{}).filter(x=>x.status==='source_error');
    const fetchNotice=fetchFailures.length?`Không tải được BCTC: ${fetchFailures.map(x=>`${x.table}${x.http_status?` HTTP ${x.http_status}`:''}`).join('; ')}. Chưa thể xác định nguồn thiếu trường.`:'';
    const missing=['pe','pb','eps'].filter(k=>record[k]==null);
    return `<div class="valuation-controls period-toolbar" role="group" aria-label="P/E, P/B và EPS theo kỳ"><span class="period-label">P/E, P/B và EPS theo kỳ</span>
      <label><input type="radio" name="valuationMode" value="quarter" ${quarterly?'checked':''}> Quý</label>
      <label><input type="radio" name="valuationMode" value="year" ${!quarterly?'checked':''}> Năm</label>
      <label>Kỳ <select id="valuationPeriod" ${rows.length?'':'disabled'}>${rows.length?rows.map(r=>`<option value="${esc(r.period)}" ${r.period===record.period?'selected':''}>${esc(r.period)}</option>`).join(''):'<option>Chưa có bản ghi</option>'}</select></label>
      </div>
      <div class="valuation-context ratio-summary"><span>Kỳ BCTC: <strong>${esc(quarterly?(record.period||'Chưa xác định'):`năm ${record.period||'Chưa có bản ghi'}`)}</strong></span>${quarterly?`<span>EPS TTM: <strong>${esc(ttm.window||'Chưa xác định')}</strong></span>`:`<span>Nguồn: <strong>${esc(sourceName(source))}</strong></span>`}</div>
      <div class="valuation-context"><span>Ngày giá: <strong>${esc(quarterly?(price.date?StockApp.formatDate(price.date):'Chưa có giá phù hợp'):(record.price_date||'Ngày giá FHSC chưa xác minh'))}</strong></span>${quarterly?`<span>${num(price.value_vnd,0)} đồng/cp · ${esc(sourceName(price.source))}</span>`:''}</div>
      ${quarterly&&display.input_origin==='reviewed_record'?'<p class="context-note notice notice--ok">Bổ sung từ BCTC đã đối chiếu.</p>':''}
      <div class="data-grid analysis-kpi-grid valuation-values">${dataCell(peLabel,num(quarterly?pe.value:record.pe,2),'lần')}${dataCell('P/B',num(quarterly?pb.value:record.pb,2),'lần')}${dataCell(epsLabel,num(quarterly?ttm.value:record.eps,0),'đồng/cp')}</div>
      ${quarterly&&pe.value==null?`<p class="context-note" role="status">P/E: N/A — ${esc(pe.reason)}</p>`:''}
      ${quarterly&&pb.value==null?`<p class="context-note" role="status">P/B: N/A — ${esc(pb.reason)}</p>`:''}
      ${quarterly&&ttm.value==null?`<p class="context-note" role="status">EPS TTM: N/A — ${esc(ttm.reason||'Chưa đủ dữ liệu')}</p>`:''}
      ${quarterly&&fetchNotice?`<p role="alert">${esc(fetchNotice)}${display.input_origin==='reviewed_record'?' Đang dùng bản ghi BCTC đã đối chiếu; không phải kết quả API mới.':''}</p>`:''}

      <details class="valuation-method"><summary>Nguồn, phương pháp & đầu vào</summary>
      ${quarterly?`<p class="context-note ratio-provenance">Kỳ BCTC: ${esc(record.period||'Chưa xác định')} · EPS TTM: ${esc(ttm.window||'Chưa xác định')}. Ngày kết thúc kỳ: ${esc(display.period_end||'Chưa xác minh')} · Công bố: ${esc(display.published_at||'Chưa xác minh')} · Phạm vi: ${display.scope==='consolidated'?'Hợp nhất':'Chưa xác minh'}. Định giá tự tính từ BCTC và giá đóng cửa; không thay ô thiếu bằng tỷ số FHSC.</p>
      <p class="context-note valuation-price">Ngày giá: ${esc(price.date?StockApp.formatDate(price.date):'Chưa có giá phù hợp')} · Giá: ${num(price.value_vnd,0)} đồng/cp · Nguồn giá: ${esc(sourceName(price.source))}. ${esc(price.selection||price.reason||'')}${price.retrospective===true?' · Tính hồi cứu: BCTC công bố sau ngày giá.':''}${price.retrospective===null?' · Ngày công bố BCTC chưa xác minh; chưa kết luận tính hồi cứu.':''}</p>
      <p class="context-note">${esc(price.adjustment_note||'')} ${esc(price.time_note||'')}</p>`:
      `<p class="context-note ratio-provenance">Nguồn: ${esc(source==='Chưa xác định'?source:source.toUpperCase())} · Kỳ BCTC: năm ${esc(record.period||'Chưa có bản ghi')} · ${record.price_date?`Ngày giá: ${esc(record.price_date)}`:'Ngày giá FHSC chưa xác minh'}. P/E và P/B là tỷ số tại ngày định giá, không phải trung bình năm. EPS thuộc kỳ tài chính năm theo nguồn; ${esc(record.eps_definition||'chưa xác định loại EPS')}.</p>`}
      ${quarterly&&fetchNotice?`<p role="alert">${esc(fetchNotice)}${display.input_origin==='reviewed_record'?' Đang dùng bản ghi BCTC đã đối chiếu; không phải kết quả API mới.':''}</p>`:''}
      ${!rows.length?`<p role="status">${fetchNotice?'Chưa đọc được bản ghi do lỗi nguồn.':'Chưa có bản ghi cho kỳ này; không dùng số năm hoặc kỳ khác thay thế.'}</p>`:!quarterly&&missing.length?`<p role="status">Bản ghi ${esc(record.period)} thiếu ${esc(missing.map(k=>({pe:'P/E',pb:'P/B',eps:'EPS'})[k]).join(', '))}; các trường này hiển thị N/A.</p>`:''}

      ${quarterly?`<div class="context-note ttm-provenance">
      ${pe.value==null?`<p role="status">P/E: N/A — ${esc(pe.reason)}</p>`:''}
      ${pb.value==null?`<p role="status">P/B: N/A — ${esc(pb.reason)}</p>`:''}
      <p>Kỳ EPS TTM: ${esc(ttm.window||'Chưa xác định')} · Nguồn: ${esc(ttm.source||'Chưa có nguồn đủ dữ liệu')}.</p>
      ${ttm.formula?`<p>${esc(ttm.formula)}. LNST: ${num(ttm.profit_ttm_vnd,0)} đồng; cổ phiếu cuối kỳ: ${num(ttm.shares_end,0)} cp.</p>`:''}
      <p>${esc(ttm.caveat||ttm.reason||'')}</p>
      <p>P/E = giá đóng cửa / EPS TTM chưa làm tròn. P/B = cùng giá đóng cửa / BVPS chưa làm tròn.</p>
      <p class="bvps-provenance">BVPS: ${num(bvps.value,3)} đồng/cp · Nguồn: ${esc(bvps.source||'Chưa đủ đầu vào')}. ${esc(bvps.formula||bvps.reason||'')}${bvps.equity_common_vnd?` · Vốn chủ phổ thông công ty mẹ: ${num(bvps.equity_common_vnd,0)} đồng; cổ phiếu cuối kỳ: ${num(bvps.shares_end,0)} cp.`:''}</p>
      ${(ttm.evidence?.profit_inputs||[]).filter(i=>i.pdf_page).map(i=>`<a href="${esc(i.source)}" target="_blank" rel="noopener">${esc(i.period)} — trang PDF ${esc(i.pdf_page)}</a>`).join(' · ')}
      ${bvps.evidence?.equity?.pdf_page?` · <a href="${esc(bvps.evidence.equity.source)}" target="_blank" rel="noopener">Vốn chủ — trang PDF ${esc(bvps.evidence.equity.pdf_page)}</a>`:''}
      ${ttm.evidence?.shares?.pdf_page?` · <a href="${esc(ttm.evidence.shares.source)}" target="_blank" rel="noopener">Cổ phiếu — trang PDF ${esc(ttm.evidence.shares.pdf_page)}</a>`:''}
      </div>`:''}</details>`;
  }
  $('tab-fundamental').addEventListener('change',event=>{
    if(event.target.name==='valuationMode')valuationMode=event.target.value;
    else if(event.target.id==='valuationPeriod')valuationPeriods[valuationMode]=event.target.value;
    else return;
    const root=$('valuationGroup');if(root&&latestBundle?.fundamental)root.innerHTML=renderValuation(latestBundle.fundamental);remember();publishChatContext();
  });

  function renderFundamental(f, scoring={}){
    const r=(f.ratios||[])[0]||{};
    const genericScore=f.score||{};
    const b=f.balance||{};
    const cf=(f.cash_flow||[])[0]||{};
    const bank=(f.bank_metrics&&f.bank_metrics.available)?f.bank_metrics:null;
    const bankFundamental=scoring.components?.fundamental||{};
    const score=scoring.components?.fundamental||genericScore;
    const bankIncome=Array.isArray(f.bank_income)?f.bank_income:[];
    const bankBalance=Array.isArray(f.bank_balance)?f.bank_balance:[];
    const bankCashFlow=Array.isArray(f.bank_cash_flow)?f.bank_cash_flow:[];
    const displayRatio=bank||r;

    const metricBlock=bank?`
      <section class="analysis-subpanel">
        <h3>Chỉ số tài chính ngân hàng${bank.period?` — ${esc(bank.period)}`:''}</h3>
        <div class="data-grid analysis-kpi-grid">
          ${dataCell('NIM', pct(bank.nim),'Biên lãi ròng')}
          ${dataCell('CIR', pct(bank.cir),'Chi phí hoạt động / thu nhập')}
          ${dataCell('LDR', pct(bank.ldr),'Dư nợ cho vay / huy động')}
          ${dataCell('NII Growth', pct(bank.nii_growth),'Tăng trưởng thu nhập lãi thuần')}
          ${dataCell('Credit Growth', pct(bank.credit_growth),'Tăng trưởng dư nợ cho vay')}
          ${dataCell('Deposit Growth', pct(bank.deposit_growth),'Tăng trưởng huy động khách hàng')}
          ${dataCell('Profit Growth', pct(bank.profit_growth),'Tăng trưởng lợi nhuận')}
          ${dataCell('Provision Growth', pct(bank.provision_growth),'Tăng trưởng dự phòng rủi ro tín dụng')}
        </div>
      </section>`:`
      <section class="analysis-subpanel">
        <h3>Cấu trúc vốn & thanh khoản</h3>
        <div class="data-grid analysis-kpi-grid">
          ${dataCell('Debt / Equity', num(f.debt_equity,2),'lần')}
          ${dataCell('Current Ratio', num(f.current_ratio,2),'lần')}
          </div></section>
        <section class="analysis-subpanel"><h3>Tăng trưởng</h3><p class="context-note">Kỳ: ${esc(f.growth_period||'Chưa xác định')} · Doanh thu thuần và LNST toàn doanh nghiệp</p><div class="data-grid analysis-kpi-grid">
          ${dataCell('Revenue QoQ', pct(f.revenue_qoq),'Tăng trưởng doanh thu so với quý trước')}
          ${dataCell('Profit QoQ', pct(f.profit_qoq),'Tăng trưởng lợi nhuận so với quý trước')}
          ${dataCell('Revenue YoY', pct(f.revenue_yoy),'N/A nếu chưa đủ lịch sử cùng kỳ')}
          ${dataCell('Profit YoY', pct(f.profit_yoy),'N/A nếu chưa đủ lịch sử cùng kỳ')}
          </div></section>
        <section class="analysis-subpanel"><h3>Dòng tiền</h3><div class="data-grid analysis-kpi-grid">
          ${dataCell('CFO / Net Income', num(f.cfo_net_income,2),'lần')}
          ${dataCell('Free Cash Flow', money(f.free_cash_flow,cf.free_cash_flow_formatted),'Dòng tiền tự do')}
          ${dataCell('FCF Margin', pct(f.fcf_margin),'FCF / Doanh thu')}

        </div>
      </section>`;

    return `
      <div class="analysis-section-head">
        <div>

          <h2>Phân tích cơ bản</h2><p>${esc(bank?.period_note||'')}</p><p>${bank?.partial_assessment?'Đánh giá một phần — còn thiếu chỉ tiêu ngân hàng.':''}</p><p>${esc(Object.entries(bank?.missing_reasons||{}).map(([k,v])=>`${k}: ${v}`).join('; '))}</p><p>${esc((score.warnings||[]).join('; '))}</p>
        </div>
        <div>${pill(score.grade?`Hạng ${score.grade}`:score.score==null?'Chưa đủ dữ liệu':`${num(score.score,0)}/100`,scoreTone(score.score))}</div>
      </div>

      <h3>Định giá</h3>
      <div id="valuationGroup">${renderValuation(f)}</div>
      <section class="analysis-subpanel profitability-group"><h3>Hiệu quả sinh lời</h3><p class="context-note">Kỳ: ${esc(bank?.period||r.year||'Chưa xác định')} · ROE, ROA và điểm giữ dữ liệu phân tích hiện có</p>
      <div class="data-grid analysis-kpi-grid">
        ${dataCell('ROE', pct(displayRatio.roe), 'Khả năng sinh lời trên VCSH')}
        ${dataCell('ROA', pct(displayRatio.roa), 'Khả năng sinh lời trên tài sản')}
        ${!bank?dataCell('Net Margin',pct(f.net_margin),'Biên lợi nhuận ròng')+dataCell('Gross Margin',pct(f.gross_margin),'Biên lợi nhuận gộp'):''}
        ${dataCell('Điểm cơ bản', (score.score==null?'N/A':`${num(score.score,0)}/100`), esc(score.grade||'N/A'))}
      </div></section>

      ${metricBlock}
      <h3 class="financial-statements-heading">Báo cáo tài chính</h3>

      <section class="analysis-subpanel">
        <h3>${bank?'Bảng cân đối ngân hàng':'Bảng cân đối kế toán'}</h3>
        ${bank?renderBankBalanceTable(bankBalance):`
        <table class="analysis-table">
          <tbody>
            <tr><td>Năm / kỳ</td><td>${esc(b.year||'N/A')}</td></tr>
            <tr><td>Tổng tài sản</td><td>${esc(money(b.total_assets,b.total_assets_formatted))}</td></tr>
            <tr><td>Tổng nợ</td><td>${esc(money(b.total_debt,b.total_debt_formatted))}</td></tr>
            <tr><td>Vốn chủ sở hữu</td><td>${esc(money(b.equity,b.equity_formatted))}</td></tr>
            <tr><td>Tiền & tương đương tiền</td><td>${esc(money(b.cash,b.cash_formatted))}</td></tr>
          </tbody>
        </table>`}
      </section>
      ${bank?`
      <section class="analysis-subpanel">
        <h3>Dòng tiền ngân hàng</h3>
        ${renderBankCashFlowTable(bankCashFlow)}
      </section>`:''}

      <section class="analysis-subpanel">
        <h3>Kết quả kinh doanh các kỳ gần nhất</h3>
        ${bank?renderBankIncomeTable(bankIncome):renderIncomeTable(f.income||[])}
      </section>`;
  }

  function renderOverview(t,f,row,monitor,scoring={}){
    const r=(f.ratios||[])[0]||{};
    const overviewBank=(f.bank_metrics&&f.bank_metrics.available)?f.bank_metrics:null;
    const overviewRatio=overviewBank||r;
    const assessment=StockApp.fundamentalAssessment(f,scoring);
    const finalScore=row.final_score ?? row.screening_score;
    const pending=latestBundle?.scope==='technical';
    const monitorData=(monitor&&monitor.success)?monitor:null;
    const monitorSignal=StockApp.signalInfo(monitor||{});
    return `
      <div class="analysis-section-head"><div><h2>Các chỉ số chính</h2></div></div>
      <div class="data-grid overview-ratios">
        ${dataCell('RSI',num(t.indicators?.rsi,2))}
        ${dataCell('P/E · '+(overviewRatio.period||r.year?'Kỳ '+esc(overviewRatio.period||r.year):'Kỳ chưa xác minh'),pending?'Đang tải':num(overviewRatio.pe,2),'lần · Tỷ số nguồn, khác nhóm định giá Quý tự tính')}
        ${dataCell('ROE',pending?'Đang tải':pct(overviewRatio.roe),overviewRatio.period||r.year?'Kỳ '+esc(overviewRatio.period||r.year):'Kỳ chưa xác minh')}
      </div>
      <div class="analysis-two-col overview-lower">
        <section class="analysis-summary-box"><h3>Đánh giá cơ bản</h3><p>${esc(pending?'Biểu đồ đã sẵn sàng. Báo cáo tài chính đang được tải nền để tính P/E, ROE và điểm tổng hợp.':assessment.summary)}</p>${pending?'<button type="button" class="button secondary" id="loadFinancialOverview">Xem tiến độ tài chính</button>':''}</section>
        <section class="analysis-summary-box"><h3>Theo dõi 5 phiên</h3>${monitorData?`<p>Biến động 5 phiên: <strong>${pct(monitorData.return_5d,2)}</strong></p><p>RS / VNINDEX: <strong>${monitorData.relative_strength_vnindex==null?'N/A':num(monitorData.relative_strength_vnindex,2)+' điểm %'}</strong></p><p>Tín hiệu: ${monitorSignal.action?pill(monitorSignal.label,'warn'):esc(monitorSignal.label)}</p>`:'<p>Chỉ tiêu sẽ được tính từ lịch sử giá; không cần chờ snapshot hằng ngày.</p>'}</section>
      </div>`;
  }

  function renderMonitor(m){
    if(!m)return '<p role="status">Đang chuẩn bị chỉ tiêu từ lịch sử giá; không cần chờ snapshot hằng ngày.</p>';
    const missing=m.missing||{},signal=StockApp.signalInfo(m),day=d=>d?StockApp.formatDate(d):'Chưa có phiên';
    const signed=(v,d=2)=>v==null?'N/A':(Number(v)>0?'+':'')+num(v,d);
    const origins={recomputed_ohlcv:'tính lại từ OHLCV',snapshot:'snapshot đã lưu'};
    const scoreMissing=missing.technical_score_change||[m.technical_score_start==null?'Thiếu điểm đầu kỳ '+day(m.start_date):'',m.technical_score_end==null?'Thiếu điểm cuối kỳ '+day(m.end_date):''].filter(Boolean).join('. ')||'Chưa có kết quả thay đổi điểm hợp lệ cho hai mốc';
    const scoreDetail=`${day(m.start_date)}: ${num(m.technical_score_start,1)} điểm → ${day(m.end_date)}: ${num(m.technical_score_end,1)} điểm`;
    const dateNote=m.scoring_trade_date?'Điểm phiên '+day(m.scoring_trade_date)+(m.end_date&&m.scoring_trade_date!==m.end_date?' (khác phiên giá)':''):'Chưa có bản ghi điểm cho phiên này';
    return `<div class="analysis-section-head monitor-heading"><div><h2>Theo dõi 5 phiên giao dịch</h2><p class="subtle">${esc(day(m.start_date))} → ${esc(day(m.end_date))} · ${m.window_price_points==null?'Số giá chưa xác minh':num(m.window_price_points,0)+' giá đóng cửa'}</p></div></div>
      <div class="monitor-groups">
       <section class="monitor-group"><h3>Biến động & rủi ro</h3><div class="data-grid">${dataCell('Biến động 5 phiên',m.return_5d==null?'N/A':signed(m.return_5d)+'%', 'Đóng cửa cuối kỳ so với trước 5 phiên')}${dataCell('Giá đóng cửa TB 5 phiên',num(m.average_close_5d,2))}${dataCell('Biến động lợi suất',pct(m.volatility_5d,2))}${dataCell('Sụt giảm lớn nhất',pct(m.max_drawdown_5d,2))}</div></section>
       <section class="monitor-group"><h3>Hiệu suất so với thị trường</h3><div class="data-grid">${dataCell('RS / VNINDEX',m.relative_strength_vnindex==null?'N/A':signed(m.relative_strength_vnindex)+' điểm %',missing.relative_strength_vnindex||'Lợi suất cổ phiếu trừ lợi suất VNINDEX')}${dataCell('RS / VN30',m.relative_strength_vn30==null?'N/A':signed(m.relative_strength_vn30)+' điểm %',missing.relative_strength_vn30||'Lợi suất cổ phiếu trừ lợi suất VN30')}</div></section>
       <section class="monitor-group monitor-record"><h3>Điểm kỹ thuật & tín hiệu</h3><div class="data-grid">${dataCell('Thay đổi điểm kỹ thuật',m.technical_score_change==null?'Chưa đủ điểm':signed(m.technical_score_change,1)+' điểm',m.technical_score_change==null?scoreMissing:scoreDetail)}${dataCell('Tổng điểm của phiên',num(m.final_score,1),dateNote)}${dataCell('Tín hiệu của phiên',signal.action?pill(signal.label,'warn'):esc(signal.label),'Phiên '+day(m.end_date))}</div></section>
      </div>
      <details class="monitor-evidence"><summary>Mốc so sánh và nguồn dữ liệu</summary><p>${esc(scoreDetail)}. Mức thay đổi = điểm cuối kỳ − điểm trước 5 phiên.</p><p>Mốc đầu: ${esc(origins[m.technical_score_origins?.start]||'Chưa xác minh nguồn điểm')}. Mốc cuối: ${esc(origins[m.technical_score_origins?.end]||'Chưa xác minh nguồn điểm')}. Có ${num(m.available_price_points,0)} giá trong lịch sử.</p>${Object.values(missing).map(x=>`<p>${esc(x)}</p>`).join('')}${signal.reason?'<p>'+esc(signal.reason)+'</p>':''}</details>
      <button id="loadAnalysisHistory" class="button secondary">Xem lịch sử phân tích</button><div id="analysisHistory"></div>`;
  }

  function renderAI(){
    $('tab-ai').innerHTML=`<div class="analysis-section-head"><div><h2>Nhận định AI</h2><p class="subtle compact">Dữ liệu kỹ thuật/cơ bản tải độc lập. Chỉ gọi Ollama khi bạn yêu cầu.</p></div></div><button id="runAI" class="button">Tạo Nhận định AI</button><div id="aiOut" class="analysis-ai-output"><p>Chưa chạy Nhận định AI.</p></div>`;
    $('runAI')?.addEventListener('click',async e=>{
      const btn=e.currentTarget,out=$('aiOut');btn.disabled=true;out.innerHTML='<p>AI đang phân tích dữ liệu…</p>';
      try{
        const full=await StockApp.api(`/api/analysis/${encodeURIComponent(symbol)}?type=full`);
        const text=full.comprehensive_analysis||full.llm_analysis||'Chưa có nhận định. Kiểm tra Ollama và thử lại.';
        StockApp.markdown(out,text);
      }catch(err){out.innerHTML=`<div class="empty-state error">${esc(err.message)}<br>Nếu liên quan Ollama, chạy <code>ollama serve</code>.</div>`;}finally{btn.disabled=false;}
    });
  }

  function renderBundle(bundle, cachedFinance=false){
    if(!bundle || String(bundle.symbol||symbol).toUpperCase()!==symbol)return;
      latestBundle = bundle;
      const t=bundle.technical||{};
      const f=bundle.fundamental||{};
      const scoring=bundle.scoring||{};
      const components=scoring.components||{};
      const row={
        final_score: scoring.final_score,
        screening_score: scoring.final_score,
        fundamental_score: StockApp.fundamentalAssessment(f,scoring).score,
        valuation_score: components.valuation?.score,
        technical_score: components.technical?.score,
        risk_score: components.risk?.score,
        grade: scoring.grade,
        eligible: scoring.eligible,
        action: scoring.action,
      };
      const m=bundle.monitor||null;
      const chartRows=bundle.chart||[];

      const componentScores=[
        ['Tổng điểm',row.final_score??row.screening_score,'Điểm tổng hợp'],
        ['Cơ bản',row.fundamental_score,'Chất lượng doanh nghiệp'],
        ['Định giá',row.valuation_score,'Định giá'],
        ['Kỹ thuật',row.technical_score,'Xu hướng & động lượng'],
        ['An toàn',row.risk_score,components.fundamental?.available===false?'Đánh giá một phần; thiếu dữ liệu tài chính':'Cao = an toàn hơn'],
      ];
      if($('analysisQuote')) $('analysisQuote').innerHTML=renderQuote(t);
      $('scoreStrip').hidden=false;
      document.querySelector('.analysis-main-panel').hidden=false;
      $('scoreStrip').innerHTML=componentScores.map(([label,value,help])=>metricCard(label,value==null?(bundle.scope==='technical'?'Đang tải':'N/A'):num(value,1),help,scoreTone(value))).join('');

      $('tab-overview').innerHTML=renderOverview(t,f,row,m,scoring);
      $('loadFinancialOverview')?.addEventListener('click',()=>document.querySelector('[data-tab="fundamental"]')?.click());
      $('tab-technical').innerHTML=bundle.technical?renderTechnical(t,chartRows):`<div class="empty-state error">${esc(bundle.errors?.technical||'Technical chưa tải được')}</div>`;
      $('tab-fundamental').innerHTML=bundle.fundamental?renderFundamental(f,scoring):`<div class="empty-state error">${esc(bundle.errors?.fundamental||(bundle.scope==='technical'?'Đang chuẩn bị tải báo cáo tài chính…':'Fundamental chưa tải được'))}</div>`;
      $('tab-monitor').innerHTML=renderMonitor(m);
      const sessionSignal=StockApp.signalInfo(m||{});if(sessionSignal.action){const chipTone=StockApp.actionInfo(sessionSignal.action)[1]||'accent';document.querySelectorAll('.monitor-record .analysis-pill,.overview-lower .analysis-pill').forEach(el=>el.classList.add('chip','chip--'+chipTone));}
      $('loadAnalysisHistory')?.addEventListener('click',async()=>{const r=await StockApp.api(`/api/monitor/${encodeURIComponent(symbol)}/analysis-history`);const rows=r.data||[];$('analysisHistory').innerHTML=rows.length?'<div class="table-wrap"><table><thead><tr><th>Loại</th><th>Ngày dữ liệu</th><th>Thời điểm phân tích</th></tr></thead><tbody>'+rows.map(x=>`<tr><td>${esc(x.kind)}</td><td>${esc(x.trade_date)}</td><td>${esc(new Date(x.analyzed_at).toLocaleString('vi-VN'))}</td></tr>`).join('')+'</tbody></table></div>':'<p>Chưa có phân tích được lưu.</p>';});
      renderAI();
      revealChartEnd();
      requestAnimationFrame(()=>{const active=document.querySelector('.analysis-tabbar .tab.active');const bar=active?.parentElement;if(bar)bar.scrollLeft=Math.max(0,active.offsetLeft-bar.offsetLeft-(bar.clientWidth-active.offsetWidth)/2);});

    if(cachedFinance){document.querySelectorAll('#scoreStrip .metric-card small').forEach(el=>el.textContent='Kết quả đã lưu từ lần phân tích trước');}
  }

  const labels={queued:'Đang chờ phân tích',running:'Đang phân tích',complete:'Đã hoàn tất',partial:'Phân tích chưa đầy đủ',failed:'Phân tích gặp lỗi',interrupted:'Bị gián đoạn'};
  function chooseBundle(view){
    const job=view.job,current=view.result||view.technical_result,saved=view.last_success?.result;
    if(job?.state==='complete')return {bundle:view.result,cachedFinance:false};
    if(saved && current)return {bundle:{...saved,...current,technical:current.technical||saved.technical,chart:current.chart?.length?current.chart:saved.chart,fundamental:saved.fundamental,scoring:saved.scoring,monitor:current.monitor||saved.monitor,scope:'saved_finance'},cachedFinance:true};
    return {bundle:current||saved,cachedFinance:Boolean(saved)};
  }
  function applyState(view){
    const job=view.job;if(!job || job.symbol!==symbol)return;
    currentJobId=job.id;jobRevision=job.revision;$('analysisStatus').dataset.jobId=job.id;
    const pinnedURL=new URL(location.href);pinnedURL.searchParams.set('chart_days',chartDays);pinnedURL.searchParams.set('job',job.id);history.replaceState(history.state,'',pinnedURL);remember();
    const active=['queued','running'].includes(job.state),choice=view.unchanged?null:chooseBundle(view);
    if(choice?.bundle){renderBundle(choice.bundle,choice.cachedFinance);chatContextId=view.chat_context_id;publishChatContext();}
    priceLoading=active&&!latestBundle?.technical;fullLoading=active;setLoading(priceLoading);
    const box=$('analysisJobMeta');
    const stamp=view.last_success?.analyzed_at||job.finished_at;
    if(box && !view.unchanged){box.textContent=[labels[job.state]||job.state,stamp?'Kết quả lưu lúc '+new Date(stamp).toLocaleString('vi-VN'):'',job.price_date?'Giá phiên '+StockApp.formatDate(job.price_date):'',choice?.cachedFinance&&view.last_success?.price_date?'Điểm/tài chính đã lưu từ phiên '+StockApp.formatDate(view.last_success.price_date):'',job.financial_periods?.length?'Kỳ đã tải: '+job.financial_periods.slice(0,3).join(', '):''].filter(Boolean).join(' · ');}
    const errors=Object.entries(job.errors||{}).filter(([k,v])=>!['reason','error_type','trace_id'].includes(k)&&typeof v==='string').map(([,v])=>v);
    if(!active&&job.state!=='complete'){if(job.finished_at)errors.push('Lỗi lúc '+new Date(job.finished_at).toLocaleString('vi-VN'));if(job.request_id)errors.push('Mã truy vết: '+job.request_id);}
    status(active?(latestBundle?.technical?'Biểu đồ đã sẵn sàng; báo cáo tài chính đang tải. Bạn có thể rời trang, kết quả sẽ được lưu.':'Đã nhận yêu cầu. Bạn có thể rời trang trong lúc phân tích.'):(job.state==='complete'?'Đã khôi phục kết quả phân tích đã lưu.':(labels[job.state]||'Chưa hoàn tất')+(errors.length?': '+errors.join(' | '):'')),!active&&job.state!=='complete',job.state==='complete');
    if(!view.unchanged){
      $('tab-fundamental')?.querySelector('.job-finance-status')?.remove();
      const note=document.createElement('div');note.className='finance-status job-finance-status'+(!active&&job.state!=='complete'?' error':'');note.setAttribute('role','status');
      if(active)note.textContent=choice?.cachedFinance?'Đang cập nhật. Bên dưới là tài chính và điểm đã lưu của lần trước.':'Đang tải báo cáo tài chính. Kết quả vẫn tiếp tục được lưu khi bạn rời trang.';
      else if(job.state==='complete')note.textContent='Đã tải báo cáo tài chính và lưu kết quả.';
      else note.textContent=(labels[job.state]||'Chưa hoàn tất')+'. '+(choice?.cachedFinance?'Giữ kết quả tài chính thành công trước đó.':'Giữ biểu đồ và các phần đã hoàn thành.');
      if(!active&&job.state!=='complete'){
        const retry=document.createElement('button');retry.type='button';retry.className='button secondary';retry.textContent='Thử lại phân tích';retry.onclick=()=>startJob(true);note.append(document.createTextNode(' '),retry);
        setLoading(false);
        if(!latestBundle?.fundamental)$('tab-fundamental').replaceChildren();
        if(!latestBundle?.technical){const action=document.createElement('button');action.type='button';action.className='button secondary';action.textContent='Thử lại';action.onclick=()=>startJob(true);$('analysisStatus').append(document.createTextNode(' '),action);}
      }
      $('tab-fundamental')?.prepend(note);
      if(!active)loadRecent();
      if(latestBundle?.technical)performance.mark('analysis-price-rendered');
      if(job.state==='complete')performance.mark('analysis-finance-ready');
    }
    clearTimeout(pollTimer);if(active)pollTimer=setTimeout(()=>pollJob(job.id),800);
  }
  let pollFailures=0;
  async function pollJob(id){
    if(disposed || currentJobId!==id)return;
    activeController=new AbortController();
    try{
      const view=await StockApp.api(`/api/analysis-jobs/${encodeURIComponent(id)}?revision=${jobRevision??''}`,{signal:activeController.signal});
      if(disposed||currentJobId!==id)return;pollFailures=0;applyState(view);
    }catch(error){
      if(disposed||error.name==='AbortError')return;
      if(++pollFailures<5)pollTimer=setTimeout(()=>pollJob(id),1500);
      else{setLoading(false);status('Chưa kết nối được để đọc tiến độ. Kết quả đã lưu vẫn được giữ. Bấm Kiểm tra lại để đọc tác vụ.',true);const btn=document.createElement('button');btn.type='button';btn.className='button secondary';btn.textContent='Kiểm tra lại';btn.onclick=()=>{pollFailures=0;restore();};$('analysisStatus').append(document.createTextNode(' '),btn);}
    }
  }
  async function registerFor(code,refresh=false){
    return StockApp.api('/api/analysis-jobs',{method:'POST',keepalive:true,body:JSON.stringify({symbol:code,chart_days:chartDays,refresh})});
  }
  async function startJob(refresh=false){
    const sequence=++requestSequence;clearTimeout(pollTimer);remember();status('Đang đăng ký yêu cầu phân tích…');
    try{const view=await registerFor(symbol,refresh);if(disposed||sequence!==requestSequence)return;pollFailures=0;applyState(view);loadRecent();}
    catch(error){if(!disposed&&sequence===requestSequence){setLoading(false);status(error.message,true);}}
  }
  async function restore(){
    if(!symbol)return;const sequence=++requestSequence;activeController=new AbortController();
    try{
      const id=new URLSearchParams(location.search).get('job');
      let view=id?await StockApp.api(`/api/analysis-jobs/${encodeURIComponent(id)}`,{signal:activeController.signal}):await StockApp.api(`/api/analysis-state/${encodeURIComponent(symbol)}?chart_days=${chartDays}`,{signal:activeController.signal});
      if(!view.job&&id)view=await StockApp.api(`/api/analysis-jobs/${encodeURIComponent(id)}`,{signal:activeController.signal});
      if(disposed||sequence!==requestSequence)return;
      if(id&&view.job?.symbol===symbol)chartDays=Number(view.job.params.chart_days);
      if(view.job && (view.job.symbol!==symbol || Number(view.job.params.chart_days)!==chartDays))view=await StockApp.api(`/api/analysis-state/${encodeURIComponent(symbol)}?chart_days=${chartDays}`);
      if(view.job)applyState(view);else await startJob(false);
    }catch(error){if(!disposed&&error.name!=='AbortError'){setLoading(false);status('Không đọc được kết quả đã lưu: '+error.message,true);}}
  }
  async function loadRecent(){
    try{const r=await StockApp.api('/api/analysis-jobs/recent?limit=6');if(disposed)return;const items=r.data||[];$('analysisRecentList').innerHTML=items.map(x=>`<a class="analysis-recent-link" href="/analysis/${encodeURIComponent(x.symbol)}?chart_days=${Number(x.params.chart_days)}&job=${encodeURIComponent(x.id)}"><strong>${esc(x.symbol)}</strong><small>${esc(labels[x.state]||x.state)}${x.price_date?' · '+esc(StockApp.formatDate(x.price_date)):''}</small></a>`).join('')||'<span class="subtle">Chưa có mã được phân tích.</span>';}catch(_){if($('analysisRecentList'))$('analysisRecentList').textContent='Chưa đọc được danh sách gần đây.';}
  }
  $('analysisSymbolForm')?.addEventListener('submit',async e=>{
    e.preventDefault();const next=String($('analysisSymbolInput')?.value||'').trim().toUpperCase();
    if(!/^[A-Z]{3}$/.test(next)){StockApp.toast('Mã cổ phiếu phải gồm đúng 3 chữ cái A-Z.',true);return;}
    const sequence=++requestSequence;remember(next);status('Đang đăng ký yêu cầu phân tích…');
    try{
      const view=await registerFor(next,false);if(disposed||sequence!==requestSequence)return;
      if(next===symbol){applyState(view);loadRecent();}
      else window.location.href=`/analysis/${encodeURIComponent(next)}?chart_days=${chartDays}`;
    }catch(error){if(!disposed&&sequence===requestSequence)status(error.message,true);}
  });
  $('refreshAnalysis')?.addEventListener('click',()=>startJob(true));
  $('addCurrentWatch')?.addEventListener('click',async()=>{
    try{
      const result=await StockApp.api('/api/watchlist',{method:'POST',body:JSON.stringify({symbol})});
      StockApp.toast(result.bootstrap?.queued?`${symbol} đã vào danh sách và đăng ký cập nhật cuối phiên`:result.bootstrap?.success?`${symbol} đã vào danh sách và có lịch sử giá`:`Đã lưu ${symbol}; có thể thử cập nhật giá lại`,result.bootstrap?.success===false);
    }catch(e){StockApp.toast(e.message,true);}
  });
  window.addEventListener('pageshow',event=>{
    if(!event.persisted)return;
    disposed=false;activeController=null;pollFailures=0;loadRecent();
    if(symbol)restore();
  });
  loadRecent();
  if(symbol){remember();restore();}
  else {const last=readMemory().last;if(last?.symbol&&/^[A-Z]{3}$/.test(last.symbol)){window.location.replace(`/analysis/${encodeURIComponent(last.symbol)}?chart_days=${Number(last.chart_days)||90}${last.job?'&job='+encodeURIComponent(last.job):''}`);return;}setLoading(false);status('Nhập mã cổ phiếu để bắt đầu phân tích.');$('analysisSymbolInput')?.focus();}
})();
