(()=>{
  const MAX_SYMBOLS=15;
  const DEFAULT_SYMBOLS=['FPT','VCB','MBB','HPG','VNM'];

  const body=document.getElementById('screeningBody');
  const meta=document.getElementById('screeningMeta');
  const field=document.getElementById('screenerChipField');
  const chipsEl=document.getElementById('screenerChips');
  const input=document.getElementById('screenerSymbolInput');
  const countEl=document.getElementById('screenerTickerCount');
  const errorEl=document.getElementById('screenerInputError');
  const runBtn=document.getElementById('runScreening');
  const reloadBtn=document.getElementById('reloadScreening');
  const newSetBtn=document.getElementById('newScreeningSet');
  const forceRefresh=document.getElementById('screenerForceRefresh');

  const filterEls={
    finalMin:document.getElementById('filterFinalMin'),
    fundamentalMin:document.getElementById('filterFundamentalMin'),
    valuationMin:document.getElementById('filterValuationMin'),
    technicalMin:document.getElementById('filterTechnicalMin'),
    safetyMin:document.getElementById('filterSafetyMin'),
    rs1dMin:document.getElementById('filterRs1dMin'),
    rs1wMin:document.getElementById('filterRs1wMin'),
    rs1mMin:document.getElementById('filterRs1mMin'),
    eligibleOnly:document.getElementById('filterEligibleOnly'),
    reset:document.getElementById('resetScreenerFilters'),
    count:document.getElementById('screenerFilterCount')
  };

  const presetButtons=[...document.querySelectorAll('.screener-preset-btn')];
  const sortSelect=document.getElementById('screenerSortSelect');
  const sortDirection=document.getElementById('screenerSortDirection');

  const FILTER_PRESETS={
    quality:{
      finalMin:65,
      fundamentalMin:65,
      safetyMin:70
    },
    momentum:{
      technicalMin:65,
      rs1wMin:0,
      rs1mMin:0
    },
    value:{
      valuationMin:70,
      safetyMin:65
    },
    strong:{
      finalMin:70,
      fundamentalMin:65,
      technicalMin:60,
      safetyMin:70,
      eligibleOnly:true
    }
  };

  let symbols=[...DEFAULT_SYMBOLS];
  let latestPayload=null;
  const sortState={key:'server',direction:'desc'};

  const normalize=(value)=>String(value||'').trim().toUpperCase();
  const valid=(symbol)=>/^[A-Z]{3}$/.test(symbol);

  const setError=(message='')=>{
    errorEl.textContent=message;
  };

  const updateCount=()=>{
    countEl.textContent=`${symbols.length} / ${MAX_SYMBOLS} mã`;
    countEl.classList.toggle('is-full',symbols.length>=MAX_SYMBOLS);
    input.disabled=symbols.length>=MAX_SYMBOLS;
  };

  const renderChips=()=>{
    chipsEl.innerHTML=symbols.map(symbol=>`
      <span class="screener-chip">
        ${StockApp.escape(symbol)}
        <button
          type="button"
          class="remove-screener-chip"
          data-symbol="${StockApp.escape(symbol)}"
          aria-label="Xóa ${StockApp.escape(symbol)}"
          title="Xóa ${StockApp.escape(symbol)}"
        >×</button>
      </span>
    `).join('');

    document.querySelectorAll('.remove-screener-chip').forEach(btn=>{
      btn.addEventListener('click',(event)=>{
        event.stopPropagation();
        symbols=symbols.filter(symbol=>symbol!==btn.dataset.symbol);
        setError('');
        renderChips();
        input.focus();
      });
    });

    updateCount();
  };

  const clearPendingSymbols=()=>{
    symbols=[];
    if(input) input.value='';
    setError('');
    renderChips();
  };

  const uniqueSymbols=(values)=>{
    const seen=new Set();
    const result=[];
    for(const value of values||[]){
      const symbol=normalize(value);
      if(!valid(symbol) || seen.has(symbol)) continue;
      seen.add(symbol);
      result.push(symbol);
    }
    return result;
  };

  const currentResultSymbols=()=>{
    const rows=latestPayload?.data;
    if(!Array.isArray(rows)) return [];
    return uniqueSymbols(rows.map(row=>row?.symbol));
  };

  const startNewComparison=()=>{
    latestPayload=null;
    if(document.getElementById('screenerResultScope'))document.getElementById('screenerResultScope').textContent='Danh sách mới · Chưa chạy';
    if(document.getElementById('screenerResultWarning'))document.getElementById('screenerResultWarning').hidden=true;
    clearPendingSymbols();
    clearFilterValues();
    clearActivePreset();
    sortState.key='server';
    sortState.direction='desc';
    if(sortSelect) sortSelect.value='server';
    syncSortDirection();
    updateFilterCount(0,0);
    meta.textContent='Bảng so sánh đã được làm trống. Hãy nhập mã để bắt đầu danh sách mới.';
    body.innerHTML='<tr><td colspan="12" class="subtle">Chưa có kết quả trong danh sách mới.</td></tr>';
    input?.focus();
  };

  const addTokens=(raw)=>{
    const tokens=String(raw||'')
      .split(/[\s,;]+/)
      .map(normalize)
      .filter(Boolean);

    if(!tokens.length) return;

    const invalid=tokens.filter(symbol=>!valid(symbol));
    if(invalid.length){
      setError(`Mã không hợp lệ: ${invalid.slice(0,5).join(', ')}. Mã cổ phiếu phải gồm 3 chữ cái.`);
    }else{
      setError('');
    }

    for(const symbol of tokens){
      if(!valid(symbol) || symbols.includes(symbol)) continue;
      if(symbols.length>=MAX_SYMBOLS){
        setError(`Tối đa ${MAX_SYMBOLS} mã mỗi lần chạy.`);
        break;
      }
      symbols.push(symbol);
    }

    input.value='';
    renderChips();
  };

  field?.addEventListener('click',()=>input?.focus());

  input?.addEventListener('keydown',(event)=>{
    if(['Enter',',',';',' '].includes(event.key)){
      event.preventDefault();
      addTokens(input.value);
      return;
    }

    if(event.key==='Backspace' && !input.value && symbols.length){
      symbols.pop();
      renderChips();
    }

    if((event.ctrlKey||event.metaKey)&&event.key==='Enter'){
      event.preventDefault();
      run();
    }
  });

  input?.addEventListener('input',()=>{
    if(/[,\s;]/.test(input.value)){
      addTokens(input.value);
    }
  });

  input?.addEventListener('paste',(event)=>{
    const pasted=event.clipboardData?.getData('text')||'';
    if(/[\s,;]/.test(pasted)){
      event.preventDefault();
      addTokens(pasted);
    }
  });

  input?.addEventListener('blur',()=>{
    if(input.value.trim()) addTokens(input.value);
  });

  const formatRs=(value)=>{
    if(value===null || value===undefined || value===''){
      return '<span class="rs-value rs-na">—</span>';
    }
    const number=Number(value);
    if(Number.isNaN(number)){
      return '<span class="rs-value rs-na">—</span>';
    }
    const cls=number>0?'rs-positive':number<0?'rs-negative':'rs-neutral';
    const sign=number>0?'+':'';
    return `<span class="rs-value ${cls}">${sign}${number.toFixed(2)}%</span>`;
  };

  const loading=(text)=>{
    meta.textContent=text;
    body.innerHTML='<tr><td colspan="12" class="subtle">Đang xử lý...</td></tr>';
  };

  const loadingUpdate=(text)=>{
    meta.textContent=text;
    if(!latestPayload || !Array.isArray(latestPayload.data) || !latestPayload.data.length){
      body.innerHTML='<tr><td colspan="12" class="subtle">Đang xử lý...</td></tr>';
    }
  };

  const attachWatchlist=()=>{
    document.querySelectorAll('.add-watch').forEach(btn=>{
      btn.addEventListener('click',async()=>{
        try{
          await StockApp.api('/api/watchlist',{
            method:'POST',
            body:JSON.stringify({symbol:btn.dataset.symbol})
          });
          StockApp.toast(`${btn.dataset.symbol} đã vào Watchlist`);
        }catch(e){
          StockApp.toast(e.message,true);
        }
      });
    });
  };

  const numberOrNull=(value)=>{
    if(value===null || value===undefined || value==='') return null;
    const parsed=Number(value);
    return Number.isFinite(parsed)?parsed:null;
  };

  const thresholdFrom=(element)=>{
    if(!element || element.value==='') return null;
    const parsed=Number(element.value);
    return Number.isFinite(parsed)?parsed:null;
  };

  const passesMin=(value,threshold)=>{
    if(threshold===null) return true;
    const parsed=numberOrNull(value);
    return parsed!==null && parsed>=threshold;
  };

  const filterRows=(rows)=>{
    const thresholds={
      final:thresholdFrom(filterEls.finalMin),
      fundamental:thresholdFrom(filterEls.fundamentalMin),
      valuation:thresholdFrom(filterEls.valuationMin),
      technical:thresholdFrom(filterEls.technicalMin),
      safety:thresholdFrom(filterEls.safetyMin),
      rs1d:thresholdFrom(filterEls.rs1dMin),
      rs1w:thresholdFrom(filterEls.rs1wMin),
      rs1m:thresholdFrom(filterEls.rs1mMin)
    };

    return rows.filter(row=>{
      if(filterEls.eligibleOnly?.checked && !row.eligible) return false;
      if(!passesMin(row.final_score??row.screening_score,thresholds.final)) return false;
      if(!passesMin(row.fundamental_score,thresholds.fundamental)) return false;
      if(!passesMin(row.valuation_score,thresholds.valuation)) return false;
      if(!passesMin(row.technical_score,thresholds.technical)) return false;
      if(!passesMin(row.risk_score,thresholds.safety)) return false;
      if(!passesMin(row.rs_1d,thresholds.rs1d)) return false;
      if(!passesMin(row.rs_1w,thresholds.rs1w)) return false;
      if(!passesMin(row.rs_1m,thresholds.rs1m)) return false;
      return true;
    });
  };

  const updateFilterCount=(shown,total)=>{
    if(filterEls.count) filterEls.count.textContent=`${shown} / ${total} mã`;
  };

  const clearActivePreset=()=>{
    presetButtons.forEach(btn=>btn.classList.remove('is-active'));
  };

  const clearFilterValues=()=>{
    [
      filterEls.finalMin,
      filterEls.fundamentalMin,
      filterEls.valuationMin,
      filterEls.technicalMin,
      filterEls.safetyMin,
      filterEls.rs1dMin,
      filterEls.rs1wMin,
      filterEls.rs1mMin
    ].forEach(el=>{if(el) el.value='';});
    if(filterEls.eligibleOnly) filterEls.eligibleOnly.checked=false;
  };

  const resetFilters=()=>{
    clearFilterValues();
    clearActivePreset();
    renderFiltered();
  };

  const applyPreset=(name)=>{
    const preset=FILTER_PRESETS[name];
    if(!preset) return;

    clearFilterValues();

    const valueTargets={
      finalMin:filterEls.finalMin,
      fundamentalMin:filterEls.fundamentalMin,
      valuationMin:filterEls.valuationMin,
      technicalMin:filterEls.technicalMin,
      safetyMin:filterEls.safetyMin,
      rs1dMin:filterEls.rs1dMin,
      rs1wMin:filterEls.rs1wMin,
      rs1mMin:filterEls.rs1mMin
    };

    Object.entries(valueTargets).forEach(([key,element])=>{
      if(element && preset[key]!==undefined) element.value=String(preset[key]);
    });

    if(filterEls.eligibleOnly){
      filterEls.eligibleOnly.checked=Boolean(preset.eligibleOnly);
    }

    clearActivePreset();
    presetButtons
      .find(btn=>btn.dataset.preset===name)
      ?.classList.add('is-active');

    renderFiltered();
  };

  const sortField=(row,key)=>{
    if(key==='final') return numberOrNull(row.final_score??row.screening_score);
    if(key==='fundamental') return numberOrNull(row.fundamental_score);
    if(key==='valuation') return numberOrNull(row.valuation_score);
    if(key==='technical') return numberOrNull(row.technical_score);
    if(key==='safety') return numberOrNull(row.risk_score);
    if(key==='rs_1d') return numberOrNull(row.rs_1d);
    if(key==='rs_1w') return numberOrNull(row.rs_1w);
    if(key==='rs_1m') return numberOrNull(row.rs_1m);
    return null;
  };

  const sortRows=(rows)=>{
    const data=[...rows];

    if(sortState.key==='server'){
      return data.sort((a,b)=>{
        const ar=numberOrNull(a.rank);
        const br=numberOrNull(b.rank);
        if(ar===null && br===null) return 0;
        if(ar===null) return 1;
        if(br===null) return -1;
        return ar-br;
      });
    }

    if(sortState.key==='symbol'){
      return data.sort((a,b)=>{
        const result=String(a.symbol||'').localeCompare(String(b.symbol||''));
        return sortState.direction==='asc'?result:-result;
      });
    }

    return data.sort((a,b)=>{
      const aValue=sortField(a,sortState.key);
      const bValue=sortField(b,sortState.key);

      if(aValue===null && bValue===null) return 0;
      if(aValue===null) return 1;
      if(bValue===null) return -1;

      const result=aValue-bValue;
      return sortState.direction==='asc'?result:-result;
    });
  };

  const syncSortDirection=()=>{
    if(!sortDirection) return;

    if(sortState.key==='server'){
      sortDirection.disabled=true;
      sortDirection.textContent='↕';
      sortDirection.title='Server Rank giữ thứ tự ranking gốc';
      return;
    }

    sortDirection.disabled=false;
    const ascending=sortState.direction==='asc';
    sortDirection.textContent=ascending?'↑':'↓';
    sortDirection.title=ascending?'Thấp → cao':'Cao → thấp';
  };

  const render=(r)=>{
    latestPayload=r||{};
    const rows=latestPayload.data||[];
    const scope=document.getElementById('screenerResultScope'),warning=document.getElementById('screenerResultWarning');
    if(scope)scope.textContent=rows.length?`Kết quả đã tải: ${rows.map(x=>x.symbol).join(', ')}${r.generated_at?' · '+new Date(r.generated_at).toLocaleString('vi-VN'):''}`:'Chưa có kết quả đã tải';
    if(warning){warning.hidden=!(r.data_status==='partial'||r.data_status==='unavailable'||r.data_warnings?.length||r.errors?.length);warning.textContent=[r.data_status==='unavailable'?'Nguồn chưa trả dữ liệu hợp lệ.':r.data_status==='partial'?'Kết quả một phần; xem thông tin lượt phân tích.':'',(r.data_warnings||[]).join(' · '),r.errors?.length?`${r.errors.length} mã gặp lỗi; chi tiết trong thông tin lượt phân tích.`:''].filter(Boolean).join(' ');}
    const filtered=filterRows(rows);
    const displayed=sortRows(filtered);
    const elapsed=r.elapsed_seconds!=null?` · ${StockApp.num(r.elapsed_seconds)}s`:'';
    const source=r.source==='web_screener'?'Bộ lọc web':'Lượt chạy gần nhất';
    const errors=(r.errors||[]).length;
    const rsCoverage=r.rs_coverage_count;
    const rsBenchmark=r.rs_benchmark||'VNINDEX';
    const rsMeta=rsCoverage!=null?` · RS ${rsCoverage}/${rows.length} vs ${rsBenchmark}`:'';

    const persistenceLabel=r.data_status==='unavailable'?'Lượt chạy không được lưu':'Kết quả đã lưu';
    const freshness=r.generated_at?`${persistenceLabel} · Phân tích lúc ${new Date(r.generated_at).toLocaleString('vi-VN')}`:`${persistenceLabel} · Chưa có thời điểm phân tích`;
    meta.textContent=(r.data_status==='unavailable'?'Không tải được dữ liệu nguồn; các dòng thiếu dữ liệu không phải kết quả lọc hợp lệ. ':r.data_status==='partial'?'Kết quả một phần; xem lỗi từng mã. ':'')+`${freshness} · ${source} · ${rows.length} mã · Đạt điều kiện ${r.eligible_count??'—'}${rsMeta}${elapsed}${errors?` · ${errors} lỗi`:''}`;
    if(r.data_warnings?.length) meta.textContent += " · " + r.data_warnings.join(" · ");
    updateFilterCount(filtered.length,rows.length);

    if(!rows.length){
      body.innerHTML='<tr><td colspan="12" class="subtle">Chưa có kết quả screening.</td></tr>';
      return;
    }

    if(!filtered.length){
      body.innerHTML='<tr><td colspan="12" class="subtle">Không có mã nào thỏa bộ lọc hiện tại.</td></tr>';
      return;
    }

    body.innerHTML=displayed.map((x,i)=>`
      <tr>
        <td>${x.rank||i+1}</td>
        <td>
          <a class="ticker-link" href="/analysis/${StockApp.escape(x.symbol)}">
            ${StockApp.escape(x.symbol)}
          </a>
          ${x.error?`<span class="screener-row-warning" title="${StockApp.escape(x.error)}">⚠</span>`:''}
        </td>
        <td><strong>${StockApp.num(x.final_score??x.screening_score)}</strong></td>
        <td>${StockApp.num(x.fundamental_score)}</td>
        <td>${StockApp.num(x.valuation_score)}</td>
        <td>${StockApp.num(x.technical_score)}</td>
        <td>${StockApp.num(x.risk_score)}</td>
        <td class="rs-col">${formatRs(x.rs_1d)}</td>
        <td class="rs-col">${formatRs(x.rs_1w)}</td>
        <td class="rs-col">${formatRs(x.rs_1m)}</td>
        <td><span class="score-pill">${StockApp.escape(x.grade||'—')}</span></td>
        <td>
          <button class="button secondary add-watch" data-symbol="${StockApp.escape(x.symbol)}">
            + Theo dõi
          </button>
        </td>
      </tr>
    `).join('');

    attachWatchlist();
  };

  const loadLatest=async()=>{
    loading('Đang tải kết quả gần nhất...');
    try{
      const r=await StockApp.api('/api/screener/latest');
      render(r);
    }catch(e){
      body.innerHTML=`<tr><td colspan="12" class="subtle">${StockApp.escape(e.message)}</td></tr>`;
      meta.textContent='Không tải được kết quả Screener.';
    }
  };

  async function run(){
    if(input?.value.trim()) addTokens(input.value);

    const pendingSymbols=[...symbols];
    const existingSymbols=currentResultSymbols();
    const requestedSymbols=uniqueSymbols([...existingSymbols,...pendingSymbols]);

    if(!requestedSymbols.length){
      setError('Hãy nhập ít nhất 1 mã cổ phiếu.');
      input?.focus();
      return;
    }

    if(requestedSymbols.length>MAX_SYMBOLS){
      const room=Math.max(0,MAX_SYMBOLS-existingSymbols.length);
      setError(
        `Bảng hiện có ${existingSymbols.length} mã. Bạn chỉ có thể thêm tối đa ${room} mã nữa (giới hạn ${MAX_SYMBOLS}).`
      );
      input?.focus();
      return;
    }

    const oldText=runBtn.textContent;
    runBtn.disabled=true;
    reloadBtn.disabled=true;
    if(newSetBtn) newSetBtn.disabled=true;
    runBtn.textContent=existingSymbols.length?'Đang cập nhật...':'Đang chạy...';

    const addedCount=requestedSymbols.filter(symbol=>!existingSymbols.includes(symbol)).length;
    loadingUpdate(
      existingSymbols.length
        ? `Đang thêm ${addedCount} mã và cập nhật bảng so sánh ${requestedSymbols.length} mã...`
        : 'Đang phân tích danh sách mã. Lần đầu có thể mất một lúc nếu chưa có cache...'
    );

    try{
      const r=await StockApp.api('/api/screener/run',{
        method:'POST',
        body:JSON.stringify({
          symbols:requestedSymbols.join(','),
          force_refresh:Boolean(forceRefresh?.checked)
        })
      });

      render(r);

      // UX rule: ticker universe is only a pending-input area.
      // Clear it after a successful run so the user can immediately type
      // another ticker to compare against the current server-ranked universe.
      clearPendingSymbols();

      if(r.data_status==='unavailable'){
        StockApp.toast('Nguồn dữ liệu chưa khả dụng; kết quả hợp lệ gần nhất được giữ lại.',true);
      }else if(existingSymbols.length && addedCount){
        StockApp.toast(`Đã thêm ${addedCount} mã · bảng so sánh hiện có ${r.count||requestedSymbols.length} mã`);
      }else{
        StockApp.toast(`Screener hoàn tất ${r.count||0} mã`);
      }
    }catch(e){
      // Keep the previous output visible when an incremental comparison fails.
      if(latestPayload){
        render(latestPayload);
        meta.textContent=`Không thể cập nhật bảng so sánh: ${e.message}`;
      }else{
        body.innerHTML=`<tr><td colspan="12" class="subtle">${StockApp.escape(e.message)}</td></tr>`;
        meta.textContent='Screener chạy thất bại.';
      }
      StockApp.toast(e.message,true);
    }finally{
      runBtn.disabled=false;
      reloadBtn.disabled=false;
      if(newSetBtn) newSetBtn.disabled=false;
      runBtn.textContent=oldText;
    }
  }

  const renderFiltered=()=>{
    if(latestPayload) render(latestPayload);
  };

  runBtn?.addEventListener('click',run);
  reloadBtn?.addEventListener('click',loadLatest);
  newSetBtn?.addEventListener('click',startNewComparison);

  [
    filterEls.finalMin,
    filterEls.fundamentalMin,
    filterEls.valuationMin,
    filterEls.technicalMin,
    filterEls.safetyMin,
    filterEls.rs1dMin,
    filterEls.rs1wMin,
    filterEls.rs1mMin
  ].forEach(el=>el?.addEventListener('input',()=>{
    clearActivePreset();
    renderFiltered();
  }));

  filterEls.eligibleOnly?.addEventListener('change',()=>{
    clearActivePreset();
    renderFiltered();
  });

  filterEls.reset?.addEventListener('click',resetFilters);

  presetButtons.forEach(btn=>{
    btn.addEventListener('click',()=>applyPreset(btn.dataset.preset));
  });

  sortSelect?.addEventListener('change',()=>{
    sortState.key=sortSelect.value||'server';
    syncSortDirection();
    renderFiltered();
  });

  sortDirection?.addEventListener('click',()=>{
    if(sortState.key==='server') return;
    sortState.direction=sortState.direction==='asc'?'desc':'asc';
    syncSortDirection();
    renderFiltered();
  });

  syncSortDirection();
  renderChips();
  loadLatest();
})();
