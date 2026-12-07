from pathlib import Path
import re,json,hashlib
R=Path.cwd();Q=R/'outputs/ui-ux-v5/_qa';baseline=json.loads((Q/'hashes-before.json').read_text(encoding='utf-8'))
def read(f):
 raw=(R/f).read_bytes();assert hashlib.sha256(raw).hexdigest()==baseline[str(Path(f))],f+' changed since baseline';return raw.decode('utf-8-sig').replace('\r\n','\n')
def write(f,s):
 p=R/f;raw=p.read_bytes() if p.exists() else b'';s=s.replace('\r\n','\n');p.write_bytes(s.replace('\n','\r\n').encode('utf-8') if b'\r\n' in raw else s.encode('utf-8'))
def rep(s,a,b):assert a in s,a[:90];return s.replace(a,b,1)
# Structural changes only. Retain every existing identifier, value, route and expression.
f='templates/base.html';s=read(f);s=rep(s,'</head>','  <link rel="stylesheet" href="{{ url_for(\'static\', filename=\'css/design_tokens.css\') }}">\n  <link rel="stylesheet" href="{{ url_for(\'static\', filename=\'css/refinement_v5.css\') }}">\n</head>');s=rep(s,'aria-expanded="false">Chat AI</button>','aria-expanded="false"><svg class="chat-launch-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M4 4h16v12H9l-5 4z"/></svg>Chat AI</button>');write(f,s)
f='templates/watchlist.html';s=read(f);s=rep(s,'<p>Giá đóng cửa và tín hiệu, với ngày dữ liệu riêng cho từng kết quả.</p></div></section>\n<div id="watchUpdateStatus"></div>','<p>Giá đóng cửa và tín hiệu, với ngày dữ liệu riêng cho từng kết quả.</p><div id="watchUpdateStatus" class="sync-meta-host"></div></div><div class="page-actions"></div></section>');start=s.index('<form id="watchAddForm"');end=s.index('</form>',start)+len('</form>');form=s[start:end];s=s[:start]+s[end:];s=rep(s,'<div class="watch-view-toolbar">','<div class="watch-toolbar"><div class="watch-view-toolbar">');s=rep(s,'</button></div>\n <div class="table-wrap"','</button></div>'+form+'</div>\n <div class="table-wrap"');write(f,s)
f='templates/portfolio.html';s=read(f);s=rep(s,'<p>Theo dõi giá vốn, phân bổ và hiệu quả các vị thế đang nắm giữ.</p></div></section>','<p>Theo dõi giá vốn, phân bổ và hiệu quả các vị thế đang nắm giữ.</p><div class="sync-meta-host"></div></div><div class="page-actions"></div></section>');s=rep(s,'id="portfolioAIResult" class="analysis-output"','id="portfolioAIResult" class="analysis-output empty-state"');write(f,s)
f='templates/dashboard.html';s=read(f);s=rep(s,'</div><button id="runMonitor"','</div><div class="page-actions"><button id="runMonitor"');s=rep(s,'>Cập nhật dữ liệu giá</button></section>','>Cập nhật dữ liệu giá</button></div></section>');count='<div class="portfolio-position-count"><strong id="portfolioCount">—</strong><span>vị thế</span></div>';assert count in s;s=s.replace(count,'',1);s=rep(s,'<h2>Danh mục đầu tư</h2>','<h2>Danh mục đầu tư '+count.replace('<div','<span').replace('</div>','</span>')+'</h2>');write(f,s)
f='templates/components/chatbot.html';s=read(f);context='  <div id="chatAnalysisContext" class="context-note" role="status"></div>\n';assert context in s;s=s.replace(context,'',1);s=rep(s,'<strong>Trợ lý AI Stock</strong>','<strong>Trợ lý AI Stock</strong>'+context.strip());write(f,s)
f='static/js/exchange_eod_status.js';s=read(f);s=rep(s,"const box=document.createElement('p');box.className='section-meta';box.setAttribute('role','status');const host=document.getElementById('watchUpdateStatus');if(host)host.append(box);else document.querySelector('main')?.prepend(box);", "const box=document.createElement('p');box.className='section-meta meta-line sync-meta';box.setAttribute('role','status');const heading=document.querySelector('.page-heading'),host=document.getElementById('watchUpdateStatus')||heading?.querySelector('.sync-meta-host'),actions=heading?.querySelector('.page-actions');if(host)host.append(box);")
s=rep(s,"const btn=document.createElement('button');btn.type='button';btn.className='button secondary';", "actions?.querySelector('.sync-refresh')?.remove();const btn=document.createElement('button');btn.type='button';btn.className='button secondary sync-refresh';")
s=rep(s,'box.append(btn);','actions?.append(btn);');s=rep(s,"const day=document.createElement('span');day.textContent=", "const day=document.createElement('span');day.className='sync-schedule';day.textContent=");s=rep(s,"const count=document.createElement('span');count.textContent=", "const count=document.createElement('span');count.className='sync-progress';count.textContent=");write(f,s)
f='static/js/shell.js';s=read(f);s=rep(s,"document.querySelectorAll('[data-ollama-summary]').forEach(el=>el.textContent=short);", "document.querySelectorAll('[data-ollama-summary]').forEach(el=>{el.textContent=short;el.classList.toggle('is-ready',ready);el.classList.toggle('is-missing',short==='Ollama · Chưa có mô hình');el.classList.toggle('is-offline',short==='Ollama · Chưa kết nối');});");write(f,s)
f='static/js/analysis_page.js';s=read(f);s=rep(s,'<fieldset class="valuation-controls"><legend>P/E, P/B và EPS theo kỳ</legend>','<div class="valuation-controls period-toolbar" role="group" aria-label="P/E, P/B và EPS theo kỳ"><span class="period-label">P/E, P/B và EPS theo kỳ</span>');s=rep(s,'</fieldset>','</div>');s=rep(s,"?'<p class=\"context-note\">Bổ sung từ BCTC đã đối chiếu.</p>'", "?'<p class=\"context-note notice notice--ok\">Bổ sung từ BCTC đã đối chiếu.</p>'")
s=rep(s,"$('tab-monitor').innerHTML=renderMonitor(m);", "$('tab-monitor').innerHTML=renderMonitor(m);\n      const sessionSignal=StockApp.signalInfo(m||{});if(sessionSignal.action){const chipTone=StockApp.actionInfo(sessionSignal.action)[1]||'accent';document.querySelectorAll('.monitor-record .analysis-pill,.overview-lower .analysis-pill').forEach(el=>el.classList.add('chip','chip--'+chipTone));}")
write(f,s)
f='static/js/watchlist_page.js';s=read(f);s=rep(s," document.dispatchEvent(new Event('stock:watchlist-changed'));restorePosition();", " body.querySelectorAll('.watch-signal').forEach(el=>{const row=rows.find(x=>x.symbol===el.closest('tr').dataset.symbol),signal=A.signalInfo(row?.latest_recommendation||{signal_status:'not_run'});if(signal.action)el.classList.add('chip','chip--'+(A.actionInfo(signal.action)[1]||'accent'));});\n document.dispatchEvent(new Event('stock:watchlist-changed'));restorePosition();");write(f,s)
f='static/js/portfolio_page.js';s=read(f);s=rep(s,"out=document.getElementById('portfolioAIResult');btn.disabled=true;", "out=document.getElementById('portfolioAIResult');out.classList.remove('empty-state');btn.disabled=true;");write(f,s)
# Centralized token values. Legacy styles use aliases, not independent colors/dimensions.
tokens='''/* AI Stock V5 — canonical design values. No external font/assets. */
:root{
 --bg-page:#0d141e;--bg-surface:#141e2b;--bg-raised:#1b2838;--bg-sunken:#0a1119;--bg-table-head:#172131;
 --border-subtle:#243246;--border-default:#2b394a;--border-strong:#3a4b61;
 --text-1:#e6edf5;--text-2:#a9b8cc;--text-3:#8b9bb1;
 --accent:#52d7ea;--accent-ink:#06222a;--accent-tint:rgba(82,215,234,.14);--accent-line:rgba(82,215,234,.40);
 --pos:#34d399;--neg:#f87171;--warn:#fbbf24;--pos-tint:rgba(52,211,153,.12);--neg-tint:rgba(248,113,113,.12);--warn-tint:rgba(251,191,36,.12);--neg-ink:#fca5a5;--nav-active:#143c47;
 --s-1:4px;--s-2:8px;--s-3:12px;--s-4:16px;--s-5:20px;--s-6:24px;--s-8:32px;--s-10:40px;--s-12:48px;
 --r-sm:6px;--r-md:8px;--r-lg:12px;--r-pill:999px;
 --h-ctl-sm:32px;--h-ctl:36px;--h-ctl-lg:40px;--h-ctl-touch:44px;--topbar-h:62px;--sidebar-w:224px;
 --shadow-float:0 12px 32px rgba(0,0,0,.45);--z-topbar:40;--z-sidebar:50;--z-overlay:60;--z-chat:70;--z-toast:80;
 --font-ui:"Segoe UI",Arial,sans-serif;--font-mono:Consolas,"Cascadia Mono",monospace;
 --fs-page:26px;--lh-page:32px;--fs-card:18px;--lh-card:24px;--fs-group:15px;--lh-group:22px;--fs-body:14px;--lh-body:22px;--fs-label:13px;--lh-label:18px;--fs-caption:12px;--lh-caption:16px;
 --fs-hero:36px;--lh-hero:40px;--fs-kpi:28px;--lh-kpi:34px;--fs-grid:24px;--lh-grid:30px;
 --fs-page-mobile:22px;--lh-page-mobile:28px;--fs-card-mobile:17px;
 --weight-body:400;--weight-medium:500;--weight-label:600;--weight-kpi:700;
 --stroke:1px;--stroke-focus:2px;--stroke-active:3px;--dot-size:8px;--chart-dot-r:3px;--icon-sm:16px;--icon-nav:20px;--chip-h:24px;--rank-size:24px;--rank-watch:20px;
 --content-max:1440px;--drawer-w:400px;--sidebar-compact-w:80px;--table-row:60px;--table-header:44px;--motion-fast:140ms;
 --row-hover:rgba(255,255,255,.03);--notice-info-bg:rgba(82,215,234,.08);--notice-ok-bg:rgba(52,211,153,.08);--notice-warn-bg:rgba(251,191,36,.08);--notice-neg-bg:rgba(248,113,113,.08);
 --color-accent:var(--accent);--semantic-warn:var(--warn);--black:#000;--white:#fff;--transparent:transparent;
'''
legacy_css=['app','chatbot','components','intelligence','workspace','cyan_workspace','usability','refinement_v4','dashboard_overview','research_workspace','screener_page']
# Match older colors by explicit semantic role and nearest ramp; all values live here.
palette={'--bg-page':'0d141e','--bg-surface':'141e2b','--bg-raised':'1b2838','--bg-sunken':'0a1119','--bg-table-head':'172131','--border-subtle':'243246','--border-default':'2b394a','--border-strong':'3a4b61','--text-1':'e6edf5','--text-2':'a9b8cc','--text-3':'8b9bb1','--color-accent':'52d7ea','--accent-ink':'06222a','--pos':'34d399','--neg':'f87171','--semantic-warn':'fbbf24','--neg-ink':'fca5a5','--nav-active':'143c47'}
extra={};sizes={};inventory=[]
def rgb(x):return tuple(int(x[i:i+2],16) for i in (0,2,4))
def color(m):
 raw=m.group()[1:].lower();raw=''.join(c*2 for c in raw) if len(raw) in (3,4) else raw
 if len(raw)==8:
  key='--legacy-color-'+raw;extra[key]='#'+raw;return 'var('+key+')'
 if raw=='000000':return 'var(--black)'
 if raw=='ffffff':return 'var(--white)'
 value=rgb(raw)
 # Preserve semantic hues of old financial states; blues in legacy chrome use cyan.
 if value[0]>170 and value[1]<170 and value[2]>60:key='--neg-ink' if value[1]>135 else '--neg'
 elif value[1]>150 and value[0]<150 and value[2]<220:key='--pos' if value[2]<value[1]*.93 else '--color-accent'
 elif value[0]>175 and value[1]>140 and value[2]<150:key='--semantic-warn'
 elif value[2]>180 and value[0]<170 and value[1]>80:key='--color-accent'
 else:key=min(palette,key=lambda k:sum((a-b)**2 for a,b in zip(value,rgb(palette[k]))))
 return 'var('+key+')'
def size(m):
 raw=m.group(1);key='--measure-'+raw.replace('.','_');sizes[key]=raw+'px';return ('-' if m.group(0).startswith('-') else '')+'var('+key+')'
for name in legacy_css:
 f='static/css/'+name+'.css';s=read(f)
 # Comments and breakpoint conditions are retained verbatim. CSS variables cannot drive media conditions.
 parts=re.split(r'(/\*[\s\S]*?\*/|@(?:media|container)[^{]+\{)',s)
 for i,part in enumerate(parts):
  if part.startswith(('/*','@media','@container')):continue
  part=re.sub(r'(font-size\s*:)\s*(\d+(?:\.\d+)?)px',lambda m:m[1]+('var(--fs-caption)' if float(m[2])<12 else m[2]+'px'),part)
  part=re.sub(r'#[0-9a-fA-F]{3,8}\b',color,part)
  def rgba(m):
   raw=m.group();key='--legacy-alpha-'+str(len(extra));
   for k,v in extra.items():
    if v==raw:return 'var('+k+')'
   extra[key]=raw;return 'var('+key+')'
  part=re.sub(r'rgba?\([^()]+\)',rgba,part)
  part=re.sub(r'(?<![\w.-])-?(\d+(?:\.\d+)?)px\b',size,part)
  parts[i]=part
 write(f,''.join(parts));inventory.append({'file':f,'component_hex_remaining':len(re.findall(r'#[0-9a-fA-F]{3,8}\b',re.sub(r'/\*[\s\S]*?\*/','', ''.join(parts))))})
for k,v in extra.items():tokens+=' '+k+':'+v+';\n'
for k,v in sorted(sizes.items(),key=lambda x:float(x[1][:-2])):tokens+=' '+k+':'+v+';\n'
tokens+='}\n';write('static/css/design_tokens.css',tokens)
(Q/'token-migration.json').write_text(json.dumps({'files':inventory,'legacy_color_count':len(extra),'legacy_geometry_count':len(sizes),'breakpoints':'Kept literal: CSS var() is not supported in @media/@container conditions.','draw_function':'Unchanged; SVG data/geometry and existing candle colors remain in JS.'},ensure_ascii=False,indent=2),encoding='utf-8');print('Applied structure/aliases; tokenized',len(inventory),'stylesheets; geometry aliases',len(sizes),'color/alpha aliases',len(extra))
