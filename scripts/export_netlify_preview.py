"""Render the current Jinja UI without importing app or accessing its database.
Keeps existing scrubbed public fixtures and static-demo adapter in netlify-preview.
"""
from pathlib import Path
import shutil
from flask import Flask,render_template
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'netlify-preview'
for name in ['demo-data.js','demo.js']:
 if not (OUT/name).is_file():raise SystemExit('Missing existing scrubbed demo fixture: '+name)
app=Flask(__name__,template_folder=str(ROOT/'templates'),static_folder=str(ROOT/'static'),static_url_path='/static')
for folder in ['css','js']:shutil.copytree(ROOT/'static'/folder,OUT/'static'/folder,dirs_exist_ok=True)
pages=[('', 'dashboard','dashboard.html','Tổng quan',''),('screener','screener','screener.html','Bộ lọc cổ phiếu',''),('analysis','analysis','stock_analysis.html','Phân tích cổ phiếu',''),('watchlist','watchlist','watchlist.html','Danh sách theo dõi',''),('portfolio','portfolio','portfolio.html','Danh mục đầu tư',''),('ai-reports','ai_reports','ai_reports.html','Báo cáo & tín hiệu',''),('settings','settings','settings.html','Cài đặt','')]
for symbol in ['ACB','HPG','MBB','FPT','VCB','VNM']:pages.append(('analysis/'+symbol,'analysis','stock_analysis.html','Phân tích '+symbol,symbol))
with app.test_request_context('/'):
 for path,page,template,title,symbol in pages:
  html=render_template(template,page=page,title=title,symbol=symbol,demo_mode=True)
  html=html.replace('</head>','<script src="/demo-data.js"></script><script src="/demo.js"></script></head>')
  if page=='analysis':
   import re
   html=re.sub(r'window.CURRENT_SYMBOL=.*?;', 'window.CURRENT_SYMBOL=window.DEMO_SYMBOL;',html)
  dest=OUT/path/'index.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(html,encoding='utf-8')
print('Exported',len(pages),'pages:',OUT)
