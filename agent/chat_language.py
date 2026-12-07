"""Vietnamese presentation over verified facts; values/formulas remain untouched."""
from datetime import date
import re
from agent.analysis_chat import num
from agent.market_lookup import UNITS,INDICATORS
from services.session_history import vn_now

def day(value):
 try:return date.fromisoformat(str(value)[:10]).strftime('%d/%m/%Y')
 except (ValueError,TypeError):return 'chưa xác minh ngày'
def signed(value,d=2):return ('+' if value>0 else '')+num(value,d)
def present(response):
 if response.get('deferred'):return response
 e=response.get('evidence') or {};symbol=e.get('symbol');parts=[]
 if symbol and 'indicators' in e:
  for key,r in e['indicators'].items():
   label=INDICATORS.get(key,(key,2))[0];v=r.get('value');d=day(r.get('date'))
   if v is None:parts.append('Mình chưa tìm thấy '+label+' của '+symbol+' trong dữ liệu đang xem.');continue
   region=('quá mua' if v>70 else 'quá bán' if v<30 else 'trung tính') if key=='rsi' else None
   text=('Mình tìm thấy '+label+' của '+symbol+' ở phiên '+d+': ' if r.get('date')!=vn_now().date().isoformat() else label+' của '+symbol+' là ')+num(v,INDICATORS.get(key,('',2))[1])
   if region:text+=', thuộc vùng '+region
   if r.get('previous_value') is not None:text+='; '+('tăng' if r['change']>0 else 'giảm' if r['change']<0 else 'không đổi')+' '+num(abs(r['change']))+' so với '+num(r['previous_value'])+' ở phiên '+day(r.get('previous_date'))
   elif r.get('previous_missing'):text+='; chưa có mốc trước cùng chu kỳ để so sánh'
   parts.append(text+'.')
 p=e.get('price') or {}
 if 'last_price' in p and 'date' in p:
  value=p.get('last_price');change=p.get('change') or {}
  if value is None:parts.append('Mình chưa có giá đóng cửa của '+symbol+' trong dữ liệu đang xem.')
  else:
   text='Giá đóng cửa của '+symbol+' là '+num(value)+' '+UNITS.get(p.get('price_unit'),'đơn vị chưa xác minh')+' (phiên '+day(p.get('date'))+')'
   if change.get('available'):
    delta=change.get('delta_vnd');text+='; '+('tăng' if change['delta_pct']>0 else 'giảm' if change['delta_pct']<0 else 'không đổi')+' '+(num(abs(delta),0)+' đồng/cp, ' if delta is not None else '')+signed(change['delta_pct'])+'% so với giá đóng cửa '+num(change.get('previous_close'))+' '+UNITS.get(p.get('price_unit'),'')+' phiên '+day(change.get('previous_date'))
   if value is not None and not change.get('available'):text+='; '+str(change.get('reason') or 'chưa có đủ hai phiên để so sánh')
   if change.get('requested_date') and change['requested_date']!=change.get('previous_date'):text+='; ngày '+day(change['requested_date'])+' không có phiên trong dữ liệu lưu, dùng phiên '+day(change.get('previous_date'))
   if p.get('date')==vn_now().date().isoformat() and change.get('bar_final') is not True:text+='; nến hôm nay chưa xác minh chốt'
   parts.append(text+'.')
 # Relative-return prose already names endpoints and uses the verified shared formula.
 if e.get('relative'):
  original=response.get('answer','');prefix=original.find(': Trong ')
  parts.append(re.sub(r'20\d{2}-\d{2}-\d{2}',lambda m:day(m[0]),original[prefix+2:] if prefix>=0 else original))
 if parts and not e.get('valuation') and not e.get('mode'):
  if any(a.get('kind')=='analyze' for a in response.get('actions',[])):parts.append('Bạn có thể bấm Phân tích để bổ sung phần còn thiếu.')
  response={**response,'answer':' '.join(parts)}
 if response.get('answer'):
  text=response['answer'].replace('Tổng điểm của bản phân tích là','Tổng điểm trong bản đang xem là').replace('Không lấy số kỳ khác để điền vào.','Mình giữ trống để tránh nhầm số của kỳ khác.').replace('Chỉ hiển thị phần đã lưu; bạn có thể bấm Phân tích để bổ sung phần thiếu.','Bạn có thể bấm Phân tích để bổ sung phần còn thiếu.').replace('Không có vị thế đang lỗ trong nhóm đủ dữ liệu.','Các vị thế đủ dữ liệu hiện đều không lỗ.').replace('Chưa có bản ghi định giá cho kỳ','Mình chưa có số liệu định giá của kỳ')
  response={**response,'answer':text}
 return response
