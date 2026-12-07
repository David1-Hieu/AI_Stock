"""Useful suggestions from local context only: no model, provider or RSS fetch."""
import re
from database import get_holdings,get_watchlist,news as newsdb
from services.chat_data import saved_context,load_stock
from services.analysis_jobs import connection,decode

def prompt(text,**extra):return {'label':text,'message':text,**extra}
def prompts(view,state=None,last_response=None):
 state=state or {};last_response=last_response or {};page=view.get('page');holdings=[h for h in get_holdings() if (h.get('quantity') or 0)>0];watch=get_watchlist();items=[]
 article_id=view.get('article_id')
 if article_id:
  article=newsdb.article(article_id)
  if article:
   action={'kind':'article','article_id':article['id'],'action':'summary'};items=[prompt('Ba ý chính của bài là gì?',action=action)]
   with connection() as c:
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='article_documents'").fetchone();doc=c.execute('SELECT text FROM article_documents WHERE article_id=?',(article['id'],)).fetchone() if exists else None
   if re.search(r'\d',str(article.get('summary') or '')+' '+str(doc['text'] if doc else '')):items.append(prompt('Con số này thuộc riêng quý hay lũy kế từ đầu năm?',action={'kind':'article','article_id':article['id'],'action':'ask','question':'Con số này thuộc riêng quý hay lũy kế từ đầu năm?'}))
   return {'opening':'Bạn muốn xem ý chính hay hỏi về một con số trong bài?','suggestions':items,'scope':'article:'+str(article_id)}
 symbol=view.get('symbol') if page in ('analysis','chat_source') else None
 if not symbol and page not in ('dashboard','portfolio','watchlist','news','screener'):symbol=state.get('symbol')
 if symbol and re.fullmatch('[A-Z]{3}',symbol):
  pinned=saved_context(view.get('analysis_context_id'))
  if page=='analysis' and not pinned:
   local=load_stock(symbol);available=(local.get('technical') or {}).get('last_price') is not None
   return {'opening':'Bạn muốn tìm hiểu điều gì về '+symbol+'? Bản đang mở vẫn đang tải.', 'suggestions':[prompt('Giá đóng cửa mới nhất đã lưu của '+symbol+' là bao nhiêu?')] if available else [],'scope':'stock-loading:'+symbol}
  p=pinned or load_stock(symbol);t=p.get('technical') or {};m=p.get('monitor') or {};f=p.get('fundamental') or {}
  relative=(last_response.get('evidence') or {}).get('relative')
  valid_window=bool(m.get('start_date') and m.get('end_date'))
  ready={index:valid_window and m.get('relative_strength_'+index.lower()) is not None for index in ('VNINDEX','VN30')}
  if state.get('symbol')==symbol and relative and state.get('market_state'):
   indices=state['market_state'].get('last_indices') or [];other='VN30' if 'VN30' not in indices else 'VNINDEX'
   if ready[other] and (state['market_state'].get('period') or {}).get('n',5)==5:items.append(prompt('Còn so với '+other+'?'))
  indicator=(t.get('indicators') or {}).get('rsi')
  if indicator is not None:
   data=p.get('lookup_data') or {};series=(data.get('indicator_series') or {}).get('rsi') or data.get('chart') or []
   from services.session_history import closed_rows,number
   history=closed_rows([{**r,'trade_date':str(r.get('date') or r.get('trade_date') or '')[:10]} for r in series])
   spec=(data.get('indicator_spec') or {}).get('rsi') or {}
   prior=next((r for r in reversed(history) if r['trade_date']<str(t.get('last_date') or '')),None)
   if prior is not None and number(prior.get('rsi')) is None:prior=None
   if spec.get('length')!=14 or spec.get('frame')!='1D' or data.get('timeframe','1D')!='1D':prior=None
   items.append(prompt('RSI của '+symbol+' thay đổi thế nào so với phiên trước?' if prior else 'RSI của '+symbol+' đang ở mức nào?'))
  target='VN30' if ready['VN30'] else 'VNINDEX' if ready['VNINDEX'] else None
  if target and not any(target in i['message'] for i in items):items.append(prompt('Trong 5 phiên qua, '+symbol+' có mạnh hơn '+target+' không?'))
  if len(items)<3 and (f.get('quarterly_valuation_ratios') or f.get('ratios')):items.append(prompt('P/E của '+symbol+' đang dùng EPS kỳ nào?'))
  if not items and t.get('last_price') is not None:items.append(prompt('Giá đóng cửa gần nhất của '+symbol+' là bao nhiêu?'))
  return {'opening':'Bạn muốn tìm hiểu điều gì về '+symbol+'?','suggestions':items[:3],'scope':'stock:'+symbol}
 relative=(last_response.get('evidence') or {}).get('relative')
 if relative and state.get('topic')=='stock':
  indices=(state.get('market_state') or {}).get('last_indices') or [];other='VN30' if 'VN30' not in indices else 'VNINDEX'
  if relative.get('relative_strength_'+other.lower()) is not None:items.append(prompt('Còn so với '+other+'?'))
 if page=='portfolio':
  opening='Bạn muốn xem lãi/lỗ hay kiểm tra tin về các mã đang nắm giữ?' if holdings else 'Danh mục đang trống. Bạn có thể xem các mã đã lưu hoặc tìm hiểu một cổ phiếu.'
  if holdings:items.extend([prompt('Vị thế nào đang lỗ nhiều nhất theo số tiền?'),prompt('Gần đây có tin gì về các mã tôi đang nắm giữ?')])
 elif page=='watchlist':
  opening='Bạn muốn xem tín hiệu hay giá của các mã đang theo dõi?' if watch else 'Bạn chưa có mã theo dõi. Bạn muốn tìm hiểu cổ phiếu nào?'
  if watch:items.append(prompt('Trong danh sách theo dõi, mã nào có tín hiệu mới trong 7 ngày?'))
 else:
  opening='Bạn muốn xem nhanh mã nào hoặc kiểm tra danh mục của mình?'
  if watch:items.append(prompt('Trong danh sách theo dõi, mã nào có tín hiệu mới trong 7 ngày?'))
  if holdings:items.append(prompt('Gần đây có tin gì về các mã tôi đang nắm giữ?'))
 if len(items)<3:
  codes=[h['symbol'] for h in holdings]+[h['symbol'] for h in watch]
  if not codes:
   with connection() as c:codes=[r[0] for r in c.execute('SELECT DISTINCT symbol FROM daily_prices WHERE symbol NOT IN ("VNINDEX","VN30") ORDER BY symbol LIMIT 3')]
  for code in dict.fromkeys(codes):
   data=load_stock(code)
   if (data.get('technical') or {}).get('last_price') is not None:items.append(prompt('Giá đóng cửa gần nhất của '+code+' là bao nhiêu?'));break
 return {'opening':opening,'suggestions':items[:3],'scope':'page:'+str(page)}
