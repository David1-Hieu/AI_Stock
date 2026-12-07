(()=>{
const form=document.getElementById('sentimentForm');if(!form)return;
const input=document.getElementById('sentimentText'),button=document.getElementById('sentimentSubmit'),status=document.getElementById('sentimentStatus'),result=document.getElementById('sentimentResult');
let busy=false,disposed=false;const controller=new AbortController();
window.addEventListener('pagehide',()=>{disposed=true;controller.abort();});
form.addEventListener('submit',async event=>{
 event.preventDefault();if(busy)return;
 if(!input.value.trim()){status.textContent='Vui lòng nhập nội dung tin.';result.hidden=true;return;}
 busy=true;button.disabled=true;result.hidden=true;status.textContent='Đang phân tích cảm xúc…';
 try{
  const data=await StockApp.api('/api/ai/sentiment/predict',{method:'POST',body:JSON.stringify({text:input.value}),signal:controller.signal});
  if(disposed)return;
  result.replaceChildren();const label=document.createElement('strong');label.textContent=data.label_vi;label.className='status-pill '+({positive:'positive',negative:'negative'}[data.label]||'');result.append(label);
  if(data.classified===false){result.hidden=false;status.textContent='Nội dung rỗng sau khi làm sạch; chưa phân loại.';return;}
  for(const [key,title] of [['positive','Tích cực'],['neutral','Trung tính'],['negative','Tiêu cực']]){const p=document.createElement('p');p.textContent=`${title}: ${(data[key+'_prob']*100).toFixed(2)}%`;result.append(p);}
  result.hidden=false;status.textContent='Đã phân tích xong.';
 }catch(error){if(!disposed)status.textContent=error.message||'Không phân tích được tin.';}
 finally{busy=false;if(!disposed)button.disabled=false;}
});
})();
