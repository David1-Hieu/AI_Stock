"""Isolated QA server: real saved RSS metadata and Qwen, controlled page-fetch failure."""
import os,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
qa=ROOT/'docs/verification/qwen-rss/qa-description.sqlite'
from database import get_db_path
with sqlite3.connect(str(get_db_path())) as src,sqlite3.connect(qa) as dst:src.backup(dst)
with sqlite3.connect(qa) as c:
 for table in ('article_documents','article_ai_cache','article_ai_turns'):
  if c.execute("select 1 from sqlite_master where name=?",(table,)).fetchone():c.execute('DELETE FROM '+table)
os.environ.update(STOCK_ANALYZE_DB=str(qa),AI_STOCK_MANAGED_RUN='0',EOD_ENABLED='false',NEWS_SCHEDULER_ENABLED='false')
import services.article_reader as reader
def unavailable(article):raise reader.ReaderError('Mô phỏng QA: trang báo không truy cập được')
reader.download=unavailable
from app import create_app
create_app().run(host='127.0.0.1',port=5009,threaded=True,use_reloader=False)
