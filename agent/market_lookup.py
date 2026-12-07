"""Deterministic Vietnamese queries over frozen UI evidence; never imports a provider."""
import re,unicodedata
from datetime import date,timedelta
from services.session_history import closed_rows,number,price_window,coherent

INDICATORS={'rsi':('RSI(14)',2),'macd':('MACD',3),'macd_signal':('Đường tín hiệu MACD',3),'macd_hist':('Độ lệch MACD',3),'ema20':('EMA20',2),'ema50':('EMA50',2),'ema200':('EMA200',2)}
UNITS={'thousand_vnd':'nghìn đồng/cp','vnd':'đồng/cp','VND':'đồng/cp','point':'điểm'}

def norm(text):return ''.join(c for c in unicodedata.normalize('NFD',text.lower().replace('đ','d')) if unicodedata.category(c)!='Mn')
def day(value):
 try:return date.fromisoformat(str(value)[:10])
 except (ValueError,TypeError):return None

def plan(message,state):
 q=norm(message);ind=[]
 # Spoken Vietnamese durations, including mười hai / hai mươi lăm; never silently take only the last word.
 units={'mot':1,'hai':2,'ba':3,'bon':4,'tu':4,'nam':5,'lam':5,'sau':6,'bay':7,'tam':8,'chin':9}
 def spoken(tokens):
  if not tokens:return 0
  if len(tokens)==1:return units.get(tokens[0],10 if tokens[0]=='muoi' else None)
  if tokens[1]=='tram' and tokens[0] in units:
   rest=[x for x in tokens[2:] if x not in ('linh','le')];n=spoken(rest);return units[tokens[0]]*100+n if n is not None else None
  if tokens[0]=='muoi' and len(tokens)==2 and tokens[1] in units:return 10+units[tokens[1]]
  if tokens[0] in units and tokens[1]=='muoi' and len(tokens)<=3:return 10*units[tokens[0]]+(units.get(tokens[2],0) if len(tokens)==3 else 0)
  return None
 pattern=r'\b((?:(?:mot|hai|ba|bon|tu|nam|lam|sau|bay|tam|chin|muoi|tram|linh|le)\s+){1,6})phien\b'
 def replace_duration(match):
  n=spoken(match[1].split());return (str(n)+' phien') if n is not None else 'ky chua ho tro phien'
 q=re.sub(pattern,replace_duration,q)
 q=re.sub(r'(\d+)\s*ngay giao dich',r'\1 phien',q)

 if re.search(r'\brsi\b',q):ind.append('rsi')
 if 'macd' in q:ind.append('macd_hist' if any(w in q for w in ('do lech','histogram')) else 'macd_signal' if any(w in q for w in ('duong tin hieu','signal')) else 'macd')
 ind+=['ema'+n for n in re.findall(r'ema\s*(20|50|200)\b',q)]
 indices=[]
 if re.search(r'vn[- ]?index',q):indices.append('VNINDEX')
 if re.search(r'vn[- ]?30',q):indices.append('VN30')
 if not indices and any(w in q for w in ('hieu suat tuong doi','manh hon thi truong','yeu hon thi truong','so voi chi so')):indices=['VNINDEX','VN30']
 price=bool(re.search(r'gia (dong cua|ma |phien|co phieu|hien tai)|dien bien gia|phien (do|nay) (tang|giam)|tang bao nhieu|giam bao nhieu|so voi thu (sau|6)|so voi (ngay |\d)',q))
 price=price or bool(re.search(r'\bgia\b',q) and not any(x in q for x in ('dinh gia','p/e','p/b','eps','bvps')))
 if ind and not re.search(r'\bgia\b|phien (do|nay) (tang|giam)',q):price=False
 follow=bool(re.search(r'^(con|the|vay|vi sao vay)|thi sao',q))
 if not(ind or indices or price) and follow and state.get('last_kinds'):
  ind=state.get('last_indicators',[]);indices=state.get('last_indices',[]);price='price' in state['last_kinds']
 if not(ind or indices or price):return None
 # Do not silently interpret an explicitly named but unsupported duration as five sessions.
 period={'kind':'sessions','n':5,'origin':'default'}
 n=re.search(r'(\d+)\s*phien',q)
 if 'ky chua ho tro phien' in q:period={'kind':'unsupported','origin':'explicit'}
 elif n:period={'kind':'sessions','n':int(n[1]),'origin':'explicit'}
 elif re.search(r'thu (sau|6) tuan truoc',q):period={'kind':'previous_friday','origin':'explicit'}
 else:
  d=re.search(r'(?<!\d)(\d{1,2})/(\d{1,2})(?:/(20\d{2}))?(?!\d)',q)
  if d:period={'kind':'date','d':int(d[1]),'m':int(d[2]),'y':int(d[3]) if d[3] else None,'origin':'explicit'}
  elif re.search(r'\d+\s*(ngay|tuan|thang)|tuan (nay|truoc)|thang (nay|truoc)|mot (tuan|thang)',q):period={'kind':'unsupported','origin':'explicit'}
  elif follow and state.get('period'):period={**state['period'],'origin':'followup'}
 p={'indicators':list(dict.fromkeys(ind)),'indices':indices,'price':price,'period':period,'change_indicator':any(w in q for w in ('phien truoc','tang','giam','thay doi')),'open':any(w in q for w in ('vi sao','tai sao','giai thich','nen mua','nen ban','rui ro','y nghia','danh gia'))}
 return p

def freeze_lookup(c,bundle,symbol):
 from database import get_daily_prices_as_of,use_database
 t=bundle.get('technical') or {};m=bundle.get('monitor') or {};end=m.get('end_date') or t.get('last_date')
 chart=[dict(r) for r in bundle.get('chart') or [] if str(r.get('date',''))[:10]<=str(t.get('last_date') or '')]
 result={'timeframe':'1D','indicator_spec':{'rsi':{'length':14,'frame':'1D','origin':'compute_indicators/chart of displayed bundle'}},'chart':chart,'monitor_prices':[],'benchmarks':{}}
 if end:
  path=c.execute('PRAGMA database_list').fetchone()[2]
  with use_database(path):
   def compact(rows):return [{k:r.get(k) for k in ('symbol','trade_date','close','source','price_unit','adjustment_basis','session_status')} for r in rows]
   result['monitor_prices']=compact(get_daily_prices_as_of(symbol,end_date=end,limit=260))
   result['benchmarks']={index:compact(get_daily_prices_as_of(index,end_date=end,limit=260)) for index in ('VNINDEX','VN30')}
 return result

def mentioned_other_symbol(c,question,current):
 candidates=set(re.findall(r'\b[A-Z]{3}\b',question)) - {'RSI','EMA','VND','EPS','TTM','MAC','HNX','ETF','ROE','ROA','GIA','HOM','NAY','SAO','THU','TAI','VOI','CHI','THE','BAN','MAI'}
 # Also recognize lower-case symbols already known locally. No Reference/FHSC request.
 for table in ('instruments','analysis_jobs'):
  if c.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():
   candidates.update(r[0] for r in c.execute('SELECT DISTINCT symbol FROM '+table) if re.fullmatch(r'[A-Z]{3}',r[0]) and re.search(r'\b'+r[0].lower()+r'\b',question.lower()))
 return sorted(candidates-{current})

def signed(value,fmt,d=2):return ('+' if value>0 else '')+fmt(value,d)
def prior_row(rows,target):
 valid=[r for r in rows if str(r.get('trade_date') or r.get('date'))[:10]<target]
 return valid[-1] if valid else None

def endpoint(rows,p,end):
 if p['kind']=='unsupported':return None,'Chưa hỗ trợ kỳ được hỏi; hỗ trợ số phiên hoặc một ngày cụ thể, không tự thay bằng 5 phiên.'
 if p['kind']=='sessions':
  n=p['n']
  if not 1<=n<=240:return None,'Số phiên cần trong khoảng 1–240; không tự đổi kỳ so sánh.'
  if len(rows)<n+1:return None,f'Cần {n+1} giá đóng cửa cho {n} phiên, bản lưu có {len(rows)}.'
  return rows[-n-1],None
 target=day(end)
 if not target:return None,'Thiếu ngày phiên của bản phân tích.'
 if p['kind']=='previous_friday':target=target-timedelta(days=target.weekday()+3)
 elif p['kind']=='date':
  try:target=date(p['y'] or target.year,p['m'],p['d'])
  except ValueError:return None,'Ngày so sánh không hợp lệ.'
 if target>day(end):return None,'Ngày so sánh nằm sau phiên của bản phân tích đang xem.'
 candidates=[r for r in rows if day(r['trade_date'])<=target]
 if not candidates:return None,'Bản lưu thiếu giá tại hoặc trước '+target.isoformat()+'.'
 return {**candidates[-1],'requested_date':target.isoformat()},None

def answer_lookup(payload,message,state,fmt):
 p=plan(message,state)
 if not p:return None
 t=payload.get('technical') or {};m=payload.get('monitor') or {};data=payload.get('lookup_data') or {};end=t.get('last_date');symbol=payload['symbol'];frame=data.get('timeframe','1D');facts={'symbol':symbol,'job_id':payload['job_id'],'analysis_date':end,'timeframe':frame};parts=[];sources=[]
 prefix=(f"Theo dữ liệu mới nhất đã lưu của {symbol} (khung {frame})" if payload.get("selection_mode")=="latest_saved" else f"Theo bản phân tích phiên {end or 'chưa xác định'} của {symbol} (khung {frame})")
 if payload.get('selection_mode')=='latest_saved' and payload.get('as_of'):prefix=f"Theo dữ liệu đã lưu của {symbol} đến ngày {payload['as_of']} (khung {frame})"
 def source(label,tab):
  if not any(s['tab']==tab for s in sources):sources.append({'label':label,'tab':tab})
 chart=[]
 for raw in data.get('chart') or []:
  row={**raw,'trade_date':str(raw.get('date',''))[:10],'source':t.get('market_source'),'price_unit':t.get('price_unit'),'adjustment_basis':'displayed_chart'}
  if row['trade_date']==end and (t.get('session_change') or {}).get('bar_final') is True:row['session_status']='provider_closed'
  chart.append(row)
 chart=closed_rows(chart)
 indicators=t.get('indicators') or {};indicator_facts={}
 for name in p['indicators']:
  observed=(data.get('indicator_dates') or {}).get(name) or end
  label,digits=INDICATORS[name];value=number(indicators.get(name));record={'value':value,'date':observed,'field':'technical.indicators.'+name,'timeframe':frame}
  if name=='rsi':record.update(period=14,regions={'overbought':'>70','oversold':'<30','neutral':'30..70 inclusive','source':'technical.detect_signals / analysis_page.renderTechnical'})
  text=f'{label}: {fmt(value,digits)}'+(f', phiên {observed}' if payload.get('selection_mode')=='latest_saved' or observed!=end else '')
  if value is not None and name=='rsi':text+=' — '+('vùng quá mua' if value>70 else 'vùng quá bán' if value<30 else 'vùng trung tính')
  if value is None:text+='; bản này chưa có giá trị'
  if p['change_indicator']:
   indicator_chart=closed_rows([{**r,'trade_date':str(r.get('date') or r.get('trade_date'))[:10]} for r in (data.get('indicator_series') or {}).get(name,[])]) if name in (data.get('indicator_series') or {}) else chart
   previous=prior_row(indicator_chart,observed or '');last=next((r for r in indicator_chart if r['trade_date']==observed),{})
   previous_value=number((previous or {}).get(name));raw_value=number(last.get(name));spec=(data.get('indicator_spec') or {}).get(name,{})
   compatible=name!='rsi' or (spec.get('length')==14 and spec.get('frame')==frame)
   if previous_value is not None and value is not None and raw_value is not None and abs(raw_value-value)<=.0051 and compatible:
    change=raw_value-previous_value;record.update(previous_value=previous_value,previous_date=previous['trade_date'],change=change,previous_field='lookup_data.chart.'+name)
    text+=f"; phiên {previous['trade_date']} là {fmt(previous_value,digits)}, {'tăng' if change>0 else 'giảm' if change<0 else 'không đổi'} {fmt(abs(change),digits)}"+(' điểm RSI' if name=='rsi' else '')
   else:record['previous_missing']=True;text+='; thiếu mốc phiên trước cùng chu kỳ/khung hoặc không cùng bản dữ liệu, chưa kết luận tăng/giảm'
  parts.append(text+'.');indicator_facts[name]=record;source('Phân tích kỹ thuật','technical')
 if indicator_facts:facts['indicators']=indicator_facts
 if p['price']:
  unit=t.get('price_unit');value=number(t.get('last_price'));change=t.get('session_change') or {};text=f'Giá đóng cửa {fmt(value)} {UNITS.get(unit,"(đơn vị chưa xác minh)")}, phiên {end}'
  wants_custom=p['period']['origin'] in ('explicit','followup') and p['period']['kind']!='sessions'
  custom_compare=wants_custom or (p['period']['kind']=='sessions' and p['period']['origin'] in ('explicit','followup'))
  if custom_compare:
   start,error=endpoint(chart,p['period'],end)
   if error:text+='; '+error;change={'available':False,'reason':error}
   elif not any(r['trade_date']==end for r in chart):text+='; thiếu nến chốt ở phiên cuối trong bản lưu';change={'available':False}
   elif not coherent([start,next(r for r in chart if r['trade_date']==end)]):text+='; hai mốc không cùng cơ sở giá';change={'available':False}
   elif start['trade_date']==end:change={'available':True,'previous_date':end,'previous_close':value,'close':value,'date':end,'delta':0,'delta_pct':0,'delta_vnd':0 if unit!='point' else None}
   else:
    import pandas as pd
    from services.session_price_change import session_price_change
    last=next(r for r in chart if r['trade_date']==end);change=session_price_change(pd.DataFrame([{**r,'date':r['trade_date']} for r in (start,last)]),symbol=symbol,price_unit=unit,latest_date=end,source=t.get('market_source'))
    change['requested_date']=start.get('requested_date')
  if change.get('available') and change.get('date')==end and number(change.get('close'))==value:
   delta=change['delta'];delta_vnd=change.get('delta_vnd');amount=(signed(delta_vnd,fmt,0)+' đồng/cp') if delta_vnd is not None else signed(delta,fmt)+' '+UNITS.get(unit,'đơn vị nguồn')
   text+=f"; so với đóng cửa phiên {change['previous_date']} ({fmt(change['previous_close'])} {UNITS.get(unit,'đơn vị nguồn')}): {amount} ({signed(change['delta_pct'],fmt)}%)"
   if change.get('requested_date') and change['requested_date']!=change['previous_date']:text+=f", ngày yêu cầu {change['requested_date']} không có phiên trong bản lưu nên dùng phiên gần nhất trước đó"
  elif not wants_custom:text+='; chưa đủ hai mốc để so sánh phiên'
  text+='; mốc là giá đóng cửa, không phải giá tham chiếu'
  from services.session_history import vn_now
  if end==vn_now().date().isoformat() and (t.get('session_change') or {}).get('bar_final') is not True:text+='; nến hôm nay chưa xác minh chốt'
  parts.append(text+'.');facts['price']={'last_price':value,'date':end,'price_unit':unit,'change':change,'field':'technical.last_price / technical.session_change' if not custom_compare else 'lookup_data.chart via session_price_change'};source('Giá và biến động phiên','technical')
 if p['indices']:
  period=p['period'];window=None;reason=None
  # Five-day answers must exactly match the tab, including partial benchmark data.
  if period['kind']=='sessions' and period['n']==5:window=m
  else:
   rows=closed_rows(data.get('monitor_prices') or []);target=m.get('end_date') or end;rows=[r for r in rows if r['trade_date']<=str(target)]
   start,error=endpoint(rows,period,target)
   if error:reason=error
   elif rows and start:
    n=sum(r['trade_date']>start['trade_date'] for r in rows)
    if n:window=price_window(rows,data.get('benchmarks'),n)
    else:reason='Hai mốc trùng nhau; chưa có khoảng phiên để đối chiếu chỉ số.'
  if window:
   start=window.get('start_date');finish=window.get('end_date');stock=window.get('return_5d');text=f"Trong {window.get('required_sessions',period.get('n',5))} phiên ({start or 'thiếu mốc đầu'} → {finish or 'thiếu mốc cuối'}), {symbol} có lợi suất {signed(stock,fmt)+'%' if stock is not None else 'N/A'}"
   for index in p['indices']:
    key=index.lower();benchmark=window.get(key+'_return_5d');relative=window.get('relative_strength_'+key)
    if benchmark is not None:text+=f"; {index} {signed(benchmark,fmt)}%"
    if relative is not None:text+=f", {symbol} {'vượt' if relative>0 else 'kém' if relative<0 else 'ngang'} {index} {fmt(abs(relative))} điểm phần trăm"
    else:text+=f"; chưa đủ {index}: "+(window.get('missing') or {}).get('relative_strength_'+key,'thiếu giá cùng cơ sở tại hai mốc')
   parts.append(text+'.');facts['relative']={k:window.get(k) for k in ('start_date','end_date','return_5d','vnindex_return_5d','vn30_return_5d','relative_strength_vnindex','relative_strength_vn30','required_sessions')};facts['relative']['definition']='stock_return_minus_benchmark_return; percentage_points';facts['relative']['field']='monitor' if period['kind']=='sessions' and period['n']==5 else 'price_window(frozen_monitor_prices,frozen_benchmarks)'
  else:parts.append('Chưa đối chiếu được kỳ yêu cầu: '+str(reason or 'thiếu dữ liệu')+'.');facts['relative']={'missing':reason}
  source('Theo dõi 5 phiên — mốc đối chiếu' if period['kind']=='sessions' and period['n']==5 else 'Lịch sử giá lưu — kỳ hỏi riêng; tab mặc định 5 phiên','monitor')
 new_state={**state,'last_kinds':(['price'] if p['price'] else [])+(['indicators'] if p['indicators'] else [])+(['relative'] if p['indices'] else []),'last_indicators':p['indicators'],'last_indices':p['indices']}
 if p['indices'] or p['period']['origin']=='explicit':new_state['period']=p['period']
 return {'answer':prefix+': '+ ' '.join(parts),'evidence':facts,'sources':sources,'state':new_state,'open':p['open']}
