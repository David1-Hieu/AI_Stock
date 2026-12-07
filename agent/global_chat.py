"""Cross-page deterministic intent/entity resolver. Reads saved data only."""
import re,copy,hashlib
from datetime import timedelta
from database import get_holdings,get_watchlist,get_latest_market_snapshot_v2,news as newsdb
from services.analysis_jobs import connection,decode,encode
from services.session_history import vn_now,price_window,number
from services.chat_data import load_stock,saved_context,local_prices,store_source,action_label
from services.portfolio_values import position_values
from agent.market_lookup import norm,plan,answer_lookup,UNITS
from agent.analysis_chat import num,select_evidence,template

RESERVED={'III','VII','VIII','XII','XIV','XVI','XIX','XXI','RSI','EPS','EMA','MACD','VND','TTM','ROE','ROA','HNX','HOSE','HSX','UPCOM','VNINDEX','VN30','ETF','GIA','HOM','NAY','SAO','THU','TAI','VOI','CHI','THE','BAN','MAI','CHO','CON','TIN','PHA','NAM'}
def symbols_in(text):
 with connection() as c:
  known=set()
  for table in ('instruments','analysis_jobs','holdings','watchlist'):
   if c.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():known.update(r[0] for r in c.execute('SELECT DISTINCT symbol FROM '+table) if r[0])
 explicit=[m[0].upper() for m in re.finditer(r'\b[A-Za-z]{3}\b',text) if m[0].upper() in known or m[0].isupper()]
 return list(dict.fromkeys(x for x in explicit if x not in RESERVED))

def result(answer,**extra):return {'success':True,'answer':answer,'method':'lookup','actions':[],**extra}
def action(symbol):return {'kind':'analyze','symbol':symbol,'label':'Phân tích '+symbol}
def links(payload,tab='technical'):
 if payload.get('source_record_id'):return [{'kind':'link','url':'/chat/source/'+payload['source_record_id'],'label':'Mở đúng bản dữ liệu '+payload['symbol']}]
 if payload.get('selection_mode')!='latest_saved' and payload.get('job_id'):return [{'kind':'link','url':'/analysis/'+payload['symbol']+'?job='+payload['job_id']+'#'+tab,'label':'Xem '+payload['symbol']+' phiên '+str((payload.get('technical') or {}).get('last_date'))}]
 return [{'kind':'link','url':store_source(payload),'label':'Xem nguồn '+payload['symbol']+' · '+str((payload.get('technical') or {}).get('last_date'))}]

def ranking(question):
 q=norm(question);holdings=[r for r in get_holdings() if (r.get('quantity') or 0)>0];total=len(holdings)
 if not total:return result('Danh mục hiện trống, chưa có vị thế để xếp hạng.',coverage={'eligible':0,'total':0})
 rows=[];excluded=[]
 if 'giam' in q and any(w in q for w in ('manh nhat','nhieu nhat','nhat phien')):
  histories={h['symbol']:local_prices(h['symbol']) for h in holdings};target=max((r[-1]['trade_date'] for r in histories.values() if r),default=None)
  for h in holdings:
   symbol=h['symbol'];p=load_stock(symbol);t=p['technical'];change=t.get('session_change') or {}
   if t.get('last_date')!=target or not change.get('available'):excluded.append({'symbol':symbol,'reason':'Thiếu hai mốc cùng cơ sở tại phiên '+str(target)});continue
   rows.append({'symbol':symbol,'date':target,'change_pct':change['delta_pct'],'previous_date':change['previous_date'],'previous_close':change['previous_close'],'close':t['last_price'],'unit':t.get('price_unit')})
  rows.sort(key=lambda r:(r['change_pct'],r['symbol']));losers=[r for r in rows if r['change_pct']<0]
  answer=(f"Phiên {target}: {losers[0]['symbol']} giảm mạnh nhất ({num(losers[0]['change_pct'])}%)." if losers else f'Phiên {target}: không có mã giảm trong nhóm đủ dữ liệu.' if rows else 'Chưa có mã đủ hai mốc cùng phiên để xếp hạng.')
  return result(answer+f' Đủ dữ liệu {len(rows)}/{total} mã; so với đóng cửa phiên trước, không phải lãi/lỗ vị thế.',table={'columns':['Mã','Phiên','Biến động (%)'], 'rows':[[r['symbol'],r['date'],num(r['change_pct'])] for r in rows]},evidence={'metric':'session_return_percent','rows':rows,'excluded':excluded},coverage={'eligible':len(rows),'total':total},actions=[{'kind':'link','url':'/portfolio','label':'Mở Danh mục'}])
 percent=any(w in q for w in ('phan tram','ty suat','%'))
 for h in holdings:
  snap=get_latest_market_snapshot_v2(h['symbol']);v=position_values(h,snap);factor={'thousand_vnd':1000,'vnd':1,'VND':1}.get(v.get('price_unit'))
  metric=v['pl_percent'] if percent else v['unrealized_pl']*factor if v['unrealized_pl'] is not None and factor is not None else None
  if metric is None:excluded.append({'symbol':h['symbol'],'reason':'Thiếu giá, đơn vị hoặc giá vốn cho phép xếp hạng này'});continue
  rows.append({**h,**v,'metric':metric,'pl_vnd':v['unrealized_pl']*factor if factor is not None else None})
 rows.sort(key=lambda r:(r['metric'],r['symbol']));losers=[r for r in rows if r['metric']<0];unit='%' if percent else ' đồng'
 answer=(f"{losers[0]['symbol']} đang lỗ nhiều nhất theo {'tỷ suất' if percent else 'số tiền'}: {num(losers[0]['metric'],2 if percent else 0)}{unit}." if losers else 'Không có vị thế đang lỗ trong nhóm đủ dữ liệu.' if rows else 'Chưa đủ dữ liệu để tính lãi/lỗ vị thế.')
 return result(answer+f' Đủ dữ liệu {len(rows)}/{total} vị thế. Lỗ chưa thực hiện = (giá dùng định giá − giá vốn) × số lượng; ngày giá ghi riêng từng mã.',table={'columns':['Mã','Ngày giá','Số lượng','Giá vốn','Giá dùng','Đơn vị giá','Lãi/lỗ (đồng)','Lãi/lỗ (%)'],'rows':[[r['symbol'],r['price_date'],num(r['quantity'],0),num(r['avg_cost']),num(r['current_price']),UNITS.get(r.get('price_unit'),'chưa xác minh'),num(r['pl_vnd'],0),num(r['pl_percent'])] for r in rows]},evidence={'metric':'position_return_percent' if percent else 'unrealized_pl_vnd','rows':rows,'excluded':excluded},coverage={'eligible':len(rows),'total':total},actions=[{'kind':'link','url':'/portfolio','label':'Mở Danh mục'}])

def watch_signals():
 codes=[r['symbol'] for r in get_watchlist()];today=vn_now().date();start=today-timedelta(days=7);rows=[];missing=[]
 with connection() as c:
  for code in codes:
   r=c.execute('SELECT * FROM recommendations WHERE symbol=? AND analysis_date>=? AND analysis_date<=? ORDER BY analysis_date DESC,id DESC LIMIT 1',(code,start.isoformat(),today.isoformat())).fetchone()
   if not r:missing.append({'symbol':code,'status':'not_recorded'});continue
   p=decode(r['payload_json']) or {};status=action_label(p.get('system_action')) if p.get('success') and p.get('system_action') else 'Không có tín hiệu kích hoạt' if p.get('success') and p.get('signals')==[] else 'Thiếu dữ liệu / sinh tín hiệu chưa hoàn tất'
   rows.append({'symbol':code,'date':r['analysis_date'],'recorded_at':r['created_at'],'status':status,'success':bool(p.get('success'))})
 return result(f"Tín hiệu mới được hiểu trong 7 ngày, {start}–{today}, theo ngày dữ liệu (không theo thời điểm tạo sau nửa đêm). Có bản ghi {len(rows)}/{len(codes)} mã theo dõi." if codes else 'Danh sách theo dõi hiện trống.',table={'columns':['Mã','Phiên','Tín hiệu / trạng thái'],'rows':[[r['symbol'],r['date'],r['status']] for r in rows]+[[r['symbol'],'Chưa có','Chưa ghi nhận trong 7 ngày'] for r in missing]},evidence={'rows':rows,'missing':missing,'from':start.isoformat(),'to':today.isoformat()},actions=[{'kind':'link','url':'/ai-reports','label':'Mở Báo cáo & tín hiệu'}])

def news_search(codes):
 from services.news_matcher import StockNewsMatcher
 from services.news_urls import canonical_url
 from database.news import _now
 newsdb.init_news_db();matcher=StockNewsMatcher();cutoff=vn_now()-timedelta(days=7);seen=set();found=[]
 # Use the existing saved catalog + ticker/company matcher; never refresh RSS or sentiment.
 for item in newsdb.catalog():
  from services.news_impact_service import parse_time
  if not item.get('published_at') or parse_time(item['published_at'])<cutoff:continue
  matches=matcher.match(item,codes)
  if not matches:continue
  identity=canonical_url(item['url'])
  if identity in seen:continue
  seen.add(identity);code=matches[0];old=newsdb.find_article(item['source'],identity,code)
  aid=old['id'] if old else newsdb.upsert_article({'external_id':identity,'symbol':code,'title':item['title'],'summary':item.get('summary') or '', 'content':item.get('content') or '', 'source':item['source'],'url':item['url'],'published_at':item['published_at'],'fetched_at':item.get('fetched_at') or _now(),'content_hash':hashlib.sha256(item['title'].encode()).hexdigest()})
  found.append({'article_id':aid,'title':item['title'],'source':item['source'],'published_at':item['published_at'],'url':item['url'],'symbols':matches})
 # Include older matched rows still within the requested time window, even if no longer in RSS catalog.
 for item in newsdb.articles(codes):
  from services.news_impact_service import parse_time
  identity=canonical_url(item['url']) if item.get('url') else str(item['id'])
  if parse_time(item['published_at'])<cutoff or identity in seen:continue
  seen.add(identity);found.append({'article_id':item['id'],'title':item['title'],'source':item['source'],'published_at':item['published_at'],'url':item['url'],'symbols':[item['symbol']]})
 found=sorted(found,key=lambda r:r['published_at'],reverse=True)[:5]
 return result(f"Kho RSS đã lưu: tìm {', '.join(codes) or 'các mã'} trong 7 ngày ({cutoff.date()}–{vn_now().date()}). "+(f'Có {len(found)} bài hiển thị; chưa chạy PhoBERT hay tải RSS mới.' if found else 'Chưa ghi nhận bài phù hợp trong phạm vi này.'),news=found,evidence={'symbols':codes,'from':cutoff.isoformat(),'to':vn_now().isoformat()},actions=[{'kind':'article','article_id':r['article_id'],'label':f"{i+1}. {r['title']}"} for i,r in enumerate(found)])

def comparison(codes,question):
 p=plan(question,{}) or {};n=(p.get('period') or {}).get('n',5)
 if (p.get('period') or {}).get('kind') not in (None,'sessions'):return result('So sánh hỗ trợ số phiên giao dịch; không tự thay kỳ đã hỏi bằng 5 phiên.')
 if not 1<=n<=240:return result('Số phiên cần trong khoảng1–240.')
 payloads={s:load_stock(s) for s in codes};hist={s:local_prices(s) for s in codes};indexes=p.get('indices') or ['VNINDEX'];all_rows=[set(r['trade_date'] for r in hist[s]) for s in codes if hist[s]]
 common=set.intersection(*all_rows) if all_rows else set()
 # Benchmark coverage is checked independently at the same stock endpoints.
 # A missing VN30 must not erase valid VNINDEX or stock returns.
 dates=sorted(common);start=dates[-n-1] if len(dates)>=n+1 else None;end=dates[-1] if dates else None;rows=[];evidence=[]
 # Align both endpoint dates and require exactly n stock sessions in that interval.
 for s in codes:
  d=payloads[s];t=d['technical'];rsi=(t.get('indicators') or {}).get('rsi');rsi_date=d['lookup_data']['indicator_dates'].get('rsi');window=None
  if start and end:
   bars=[r for r in hist[s] if start<=r['trade_date']<=end]
   if len(bars)==n+1:window=price_window(bars,{i:local_prices(i,end) for i in indexes},n)
  rows.append([s,num((window or {}).get('return_5d')),num(rsi),rsi_date or 'Chưa có',*[num((window or {}).get('relative_strength_'+i.lower())) for i in indexes]])
  evidence.append({'symbol':s,'window':window,'rsi':rsi,'rsi_date':rsi_date})
 eligible=sum(x['window'] is not None for x in evidence)
 return result((f"So sánh {n} phiên cùng hai mốc {start} → {end}." if start else f'Chưa có đủ {n+1} mốc chung để so sánh lợi suất; vẫn hiển thị RSI có ngày riêng.')+f' Đủ dữ liệu lợi suất {eligible}/{len(codes)} mã; RS dùng điểm phần trăm.',table={'columns':['Mã','Lợi suất (%)','RSI(14)','Ngày RSI',*[f'Vượt/kém {i} (điểm %)' for i in indexes]],'rows':rows},evidence={'start':start,'end':end,'series':evidence},actions=[link for d in payloads.values() for link in links(d)],coverage={'eligible':eligible,'total':len(codes)})

def resolve(message,state,view,action_body=None):
 state=copy.deepcopy(state or {});q=norm(message);action_body=action_body or {};codes=symbols_in(message);pinned=saved_context(view.get('analysis_context_id'))
 if not pinned and view.get('source_id'):
  with connection() as c:
   row=c.execute('SELECT payload_json FROM chat_source_records WHERE id=?',(str(view['source_id']),)).fetchone() if c.execute("SELECT 1 FROM sqlite_master WHERE name='chat_source_records'").fetchone() else None
  if row:pinned=(decode(row['payload_json']) or {}).get('snapshot_payload');pinned=copy.deepcopy(pinned) if pinned else None
  if pinned:pinned['source_record_id']=view['source_id'];pinned['selection_mode']='snapshot'

 if action_body.get('kind')=='article':
  article=newsdb.article(action_body.get('article_id')) if isinstance(action_body.get('article_id'),int) else None
  if not article:return result('Không tìm thấy bài đã chọn trong kho tin.'),state
  state.update(article_id=article['id'],article_title=article['title'],symbol=article['symbol'],topic='article')
  return {'deferred':'article','body':{'article_id':article['id'],'action':action_body.get('action','ask'),'message':action_body.get('question',action_body.get('message','')),'refresh_content':bool(action_body.get('refresh_content'))}},state
 ordinal=re.search(r'bai (?:thu )?(mot|hai|ba|bon|nam|\d+)',q)
 if ordinal and state.get('news_results'):
  index={'mot':1,'hai':2,'ba':3,'bon':4,'nam':5}.get(ordinal[1],int(ordinal[1]) if ordinal[1].isdigit() else 0)-1
  if not 0<=index<len(state['news_results']):return result('Danh sách vừa hiển thị không có bài thứ đó.'),state
  state.update(article_id=state['news_results'][index]['article_id'],article_title=state['news_results'][index]['title'],topic='article');return {'deferred':'article','body':{'article_id':state['article_id'],'action':'summary' if any(x in q for x in ('tom tat','ba y chinh','y chinh cua bai')) else 'ask','message':''}},state
 if state.get('topic')=='article' and state.get('article_id') and not codes and not re.search(r'rsi|macd|ema|vn30|vnindex|p/e|p/b|gia co phieu|danh muc|theo doi',q):return {'deferred':'article','body':{'article_id':state['article_id'],'action':'summary' if any(x in q for x in ('tom tat','ba y chinh','y chinh cua bai')) else 'ask','message':message}},state
 if (('danh muc' in q or view.get('page')=='portfolio') and ('nhat' in q or 'xep hang' in q) and any(w in q for w in ('giam','lo ','lai ','vi the'))) or ('vi the' in q and any(x in q for x in ('lo','lai'))) or (any(x in q for x in ('lo nhieu','lo bao nhieu')) and state.get('topic')=='portfolio'):
  state.update(topic='portfolio',last_rank_question=message);r=ranking(message);state['last_response']=r;return r,state
 if state.get('topic') in ('portfolio','watchlist','news') and not codes and re.search(r'^(vi sao|tai sao|con.*phan tram)',q):
  if state.get('topic')=='portfolio' and 'phan tram' in q:return ranking('Vị thế nào lỗ nhiều nhất phần trăm?'),state
  previous=state.get('last_response') or {};return result(previous.get('answer','Chưa có kết quả để giải thích.')+' Đây là kết quả từ dữ liệu đã lưu trong phạm vi đã nêu, chưa đủ căn cứ quy nguyên nhân cho một tin cụ thể.',evidence=previous.get('evidence'),actions=previous.get('actions',[])),state
 if 'theo doi' in q and ('tin hieu' in q or 'tin moi' in q):
  state['topic']='watchlist';r=watch_signals();state['last_response']=r;return r,state
 if re.search(r'tin (gi|tuc|nao)|gan day.*tin|co tin',q) and not 'tin hieu' in q:
  wanted=codes or ([h['symbol'] for h in get_holdings() if (h.get('quantity') or 0)>0] if any(w in q for w in ('danh muc','dang nam giu','toi dang nam')) else [state['symbol']] if state.get('symbol') else [])
  if not wanted:return result('Bạn muốn tìm tin cho mã nào?'),state
  r=news_search(wanted);state.update(topic='news',symbol=wanted[0] if len(wanted)==1 else state.get('symbol'),news_results=r.get('news',[]),last_response=r);return r,state
 if len(codes)>1 and ('so sanh' in q or 'doi chieu' in q):state.update(topic='comparison',symbols=codes);return comparison(codes,message),state
 ref_view=any(x in q for x in ('ma nay','phien nay','trong ban nay','ban dang xem'))
 follow=bool(re.search(r'^(con|vi sao vay|the|vay)|thi sao',q));latest=any(x in q for x in ('moi nhat','gan nhat da luu'))
 if ref_view and view.get('page')=='analysis' and not pinned and not latest:
  code=view.get('symbol') or state.get('symbol') or 'cổ phiếu này'
  return result('Mình đang đợi dữ liệu của bản '+code+' bạn vừa mở. Bạn có thể chờ bản này tải xong hoặc hỏi dữ liệu mới nhất đã lưu.',data_pending=True),state
 symbol=codes[0] if codes else ((pinned or {}).get('symbol') or view.get('symbol')) if ref_view and (pinned or view.get('symbol')) else state.get('symbol') if follow or state.get('topic')=='stock' else (pinned or {}).get('symbol')
 if not symbol:
  choices=[h['symbol'] for h in get_holdings() if (h.get('quantity') or 0)>0];return result('Bạn muốn hỏi mã nào?'+(' Danh mục đang có: '+', '.join(choices)+'.' if choices else ''),actions=[{'kind':'prompt','label':s,'message':'Giá và RSI của '+s+' mới nhất đã lưu?'} for s in choices]),state
 mode='quarter' if any(w in q for w in ('quy','ttm')) and any(w in q for w in ('eps','p/e','p/b','dinh gia')) else 'year' if re.search(r'nam(?: 20\d{2}|$)|theo nam',q) and any(w in q for w in ('eps','p/e','p/b','dinh gia')) and not 'phien' in q else (state.get('valuation_mode') if follow and not ref_view else view.get('valuation_mode')) or state.get('valuation_mode') or 'quarter'
 as_of=None;match=re.search(r'(\d{1,2})/(\d{1,2})/(20\d{2})',q)
 if match and not 'so voi' in q:
  from datetime import date
  try:as_of=date(int(match[3]),int(match[2]),int(match[1])).isoformat()
  except ValueError:return result('Ngày được hỏi không hợp lệ.'),state
 if not as_of and follow and not latest:as_of=state.get('as_of')
 choose_pinned=bool(pinned and pinned.get('symbol')==symbol and not latest and not as_of and (ref_view or not follow))
 context_id=view.get('analysis_context_id') if choose_pinned else None;source_id=view.get('source_id') if choose_pinned else None
 if follow and (state.get('selection')=='snapshot' or state.get('query_source_id')) and not codes and not latest and not ref_view:
  chosen=saved_context(state.get('analysis_context_id'))
  if not chosen and (state.get('query_source_id') or state.get('source_id')):
   with connection() as c:row=c.execute('SELECT payload_json FROM chat_source_records WHERE id=?',(state.get('query_source_id') or state['source_id'],)).fetchone()
   if row:chosen=(decode(row['payload_json']) or {}).get('snapshot_payload');chosen=copy.deepcopy(chosen) if chosen else None
   if chosen:chosen['source_record_id']=state.get('query_source_id') or state['source_id'];chosen['selection_mode']='snapshot'
  choose_pinned=bool(chosen);pinned=chosen or pinned
  if chosen:context_id=state.get('analysis_context_id');source_id=state.get('query_source_id') or state.get('source_id')
 payload=copy.deepcopy(pinned) if choose_pinned else load_stock(symbol,as_of)
 if not choose_pinned:payload['selection_mode']='latest_saved';payload['as_of']=as_of
 if not as_of and latest:state['as_of']=None
 selection='snapshot' if choose_pinned else 'latest';state.update(topic='stock',symbol=symbol,valuation_mode=mode,selection=selection,analysis_context_id=context_id if choose_pinned else None,source_id=source_id if choose_pinned else None,as_of=as_of)
 effective=re.sub(r'(?:ngay\s*)?\d{1,2}/\d{1,2}/20\d{2}','',message,flags=re.I) if as_of else message
 # Short symbol follow-up inherits the previous kind/index/window without inventing a new intent.
 query_state=state.get('market_state') or {};lookup=answer_lookup(payload,effective,query_state,num)
 if lookup:
  state['market_state']=lookup['state'];state['last_intent']='market_lookup';r=result(lookup['answer'],evidence=lookup['evidence'],context={'symbol':symbol,'selection':selection,'as_of':as_of,'job_id':payload.get('job_id')},actions=links(payload,'monitor' if lookup['evidence'].get('relative') else 'technical'))
  source=next((a['url'].split('/chat/source/',1)[1] for a in r['actions'] if '/chat/source/' in a.get('url','')),None)
  state['query_source_id']=source
  if lookup['open']:
   if lookup['evidence'].get('relative'):r['answer']+=' Mức vượt/kém là chênh lệch lợi suất cùng kỳ; chưa có bằng chứng quy biến động cho tin tức cụ thể.'
   else:r={'deferred':'explain','base':r,'facts':lookup['evidence'],'message':message}
 else:
  intent='valuation' if any(w in q for w in ('p/e','p/b','eps','dinh gia')) else 'monitor' if any(w in q for w in ('diem','tin hieu')) else 'summary'
  if follow and state.get('last_intent') in ('valuation','monitor'):intent=state['last_intent']
  period=view.get('valuation_period') or state.get('valuation_period')
  year=re.search(r'nam (20\d{2})',q)
  if mode=='year' and year:period=year[1]
  if mode=='year' and period and '-Q' in str(period):period=None
  if mode=='quarter' and period and '-Q' not in str(period):period=None
  e=select_evidence(payload,mode,period,intent);r=result(template(e,intent),evidence=e,actions=links(payload,'fundamental' if intent=='valuation' else 'monitor' if intent=='monitor' else 'overview'))
  state.update(last_intent=intent,valuation_period=e.get('period',period))
  if intent=='monitor':
   m=payload.get('monitor') or {};r['answer']+=' Tổng điểm '+num(m.get('final_score'),1)+' thuộc phiên '+str(m.get('scoring_trade_date') or 'chưa có')+'.'
   score=payload.get('technical_score_latest')
   if score:r['answer']+=' Điểm kỹ thuật '+num(score.get('technical_score'),1)+' thuộc phiên '+score['trade_date']+'.';r['evidence']['technical_score_latest']=score
  if intent=='summary' and payload.get('selection_mode')=='latest_saved':
   t=payload['technical'];sc=payload.get('scoring') or {};r['answer']=f"{symbol}: giá {num(t.get('last_price'))} {UNITS.get(t.get('price_unit'),'(đơn vị chưa xác minh)')}, phiên {t.get('last_date') or 'chưa có'}. RSI(14) {num((t.get('indicators') or {}).get('rsi'))}, phiên {payload.get('lookup_data',{}).get('indicator_dates',{}).get('rsi') or 'chưa có'}. Tổng điểm {num(sc.get('final_score'),1)} thuộc phiên {sc.get('trade_date') or 'chưa có'}; điểm được ghi nhận riêng theo phiên phân tích."
 t=payload.get('technical') or {};requested=plan(effective,query_state) or {};missing=not t.get('last_date') or (not lookup and intent=='summary' and not (t.get('indicators') or {})) or (not lookup and intent=='valuation' and (r.get('evidence') or {}).get('record_missing'))
 missing=missing or (requested.get('price') and number(t.get('last_price')) is None)
 missing=missing or any(number((t.get('indicators') or {}).get(k)) is None for k in requested.get('indicators',[]))
 if lookup and any(w in q for w in ('p/e','p/b','eps','dinh gia')) and not r.get('deferred'):
  period=view.get('valuation_period') or state.get('valuation_period');e=select_evidence(payload,mode,period,'valuation')
  r['answer']+=' '+template(e,'valuation');r['evidence']['valuation']=e
  missing=missing or e.get('record_missing',False)
 if missing and not r.get('deferred'):
  r['actions'].append(action(symbol));r['answer']+=' Chỉ hiển thị phần đã lưu; bạn có thể bấm Phân tích để bổ sung phần thiếu.'
 return r,state
