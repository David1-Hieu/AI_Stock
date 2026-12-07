(()=>{
  const bubble=document.getElementById('chatBubble');
  const panel=document.getElementById('chatPanel');
  const close=document.getElementById('chatClose');
  const form=document.getElementById('chatForm');
  const input=document.getElementById('chatInput');
  const messages=document.getElementById('chatMessages');
  let selectedNews=null;
  document.addEventListener('stock:ask-news',e=>{selectedNews=e.detail;openChat();input.value=`Giải thích tác động của tin: ${selectedNews.title}`;input.focus();});

  if(!bubble||!panel)return;

  const openChat=()=>{
    panel.hidden=false;
    panel.setAttribute('aria-hidden','false');
    bubble.setAttribute('aria-expanded','true');
    input?.focus();
  };

  const closeChat=()=>{
    panel.hidden=true;
    panel.setAttribute('aria-hidden','true');
    bubble.setAttribute('aria-expanded','false');
    bubble.focus();
  };

  bubble.addEventListener('click',()=>{
    if(panel.hidden) openChat();
    else closeChat();
  });

  close?.addEventListener('click',(event)=>{
    event.preventDefault();
    event.stopPropagation();
    closeChat();
  });

  document.addEventListener('keydown',(event)=>{
    if(event.key==='Escape'&&!panel.hidden) closeChat();
  });

  const add=(text,role)=>{
    const d=document.createElement('div');
    d.className=`chat-msg ${role}`;
    d.textContent=text;
    messages.appendChild(d);
    messages.scrollTop=messages.scrollHeight;
  };

  document.querySelectorAll('[data-chat-prompt]').forEach(btn=>btn.addEventListener('click',()=>{input.value=btn.dataset.chatPrompt;input.focus();}));
  form?.addEventListener('submit',async e=>{
    e.preventDefault();
    const text=input.value.trim();
    if(!text||form.dataset.busy)return;
    form.dataset.busy='true';form.querySelector('button').disabled=true;
    add(text,'user');
    input.value='';
    add('Đang phân tích context...','assistant');
    const placeholder=messages.lastElementChild;
    try{
      const body={message:text,page:document.body.dataset.page||'',symbol:selectedNews?.symbol||document.body.dataset.symbol||'',news_id:selectedNews?.news_id};selectedNews=null;
      const r=await StockApp.api('/api/chat',{method:'POST',body:JSON.stringify(body)});
      StockApp.markdown(placeholder,r.answer||'Chưa có phản hồi. Kiểm tra Ollama và thử lại.');messages.scrollTop=messages.scrollHeight; if(r.answer&&Array.isArray(r.sources)) StockApp.renderSources(placeholder,r.sources);
    }catch(err){
      console.error(err);placeholder.textContent=err.message||'Không thể nhận phản hồi từ trợ lý AI. Vui lòng thử lại.';
    }finally{delete form.dataset.busy;form.querySelector('button').disabled=false;}
  });
})();
