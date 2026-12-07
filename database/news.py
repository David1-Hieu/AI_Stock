"""Additive news persistence; every call uses the application's configured SQLite DB."""
import json
from database import _db, _rows
from datetime import datetime
from zoneinfo import ZoneInfo

def _now():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(microsecond=0).isoformat()

def init_news_db():
    with _db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS news_feed_state (feed_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS news_collection_runs (id TEXT PRIMARY KEY, trigger TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS news_collection_lock (id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT NOT NULL, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS news_scheduler_state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS news_url_aliases (url_key TEXT PRIMARY KEY, canonical_key TEXT NOT NULL, reason TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS news_rss_catalog (url_key TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS news_refresh_state (provider TEXT PRIMARY KEY, last_success TEXT);
        CREATE TABLE IF NOT EXISTS news_articles (
          id INTEGER PRIMARY KEY, external_id TEXT NOT NULL, symbol TEXT NOT NULL,
          title TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '', content TEXT NOT NULL DEFAULT '',
          source TEXT NOT NULL, url TEXT, published_at TEXT NOT NULL, fetched_at TEXT NOT NULL,
          content_hash TEXT NOT NULL, UNIQUE(source,external_id,symbol));
        CREATE TABLE IF NOT EXISTS news_sentiments (
          news_id INTEGER NOT NULL REFERENCES news_articles(id), model_version TEXT NOT NULL,
          content_hash TEXT NOT NULL, label TEXT NOT NULL, positive_prob REAL NOT NULL,
          neutral_prob REAL NOT NULL, negative_prob REAL NOT NULL, confidence REAL NOT NULL,
          sentiment_score REAL NOT NULL, impact_score REAL NOT NULL, severity TEXT NOT NULL,
          analyzed_at TEXT NOT NULL, UNIQUE(news_id,model_version,content_hash));
        CREATE TABLE IF NOT EXISTS news_alerts (
          id INTEGER PRIMARY KEY, news_id INTEGER NOT NULL REFERENCES news_articles(id),
          symbol TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL,
          is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, UNIQUE(news_id));
        CREATE INDEX IF NOT EXISTS idx_news_symbol_time ON news_articles(symbol,published_at);
        CREATE INDEX IF NOT EXISTS idx_sentiment_content ON news_sentiments(model_version,content_hash);
        CREATE INDEX IF NOT EXISTS idx_alert_symbol_read ON news_alerts(symbol,is_read);
        """)

def upsert_article(item):
    keys=['external_id','symbol','title','summary','content','source','url','published_at','fetched_at','content_hash']
    with _db() as c:
        c.execute('INSERT INTO news_articles ('+','.join(keys)+') VALUES ('+','.join('?' for _ in keys)+') ON CONFLICT(source,external_id,symbol) DO UPDATE SET title=excluded.title,summary=excluded.summary,content=excluded.content,url=excluded.url,published_at=excluded.published_at,fetched_at=excluded.fetched_at,content_hash=excluded.content_hash',[item.get(k) for k in keys])
        return c.execute('SELECT id FROM news_articles WHERE source=? AND external_id=? AND symbol=?',(item['source'],item['external_id'],item['symbol'])).fetchone()['id']

def get_sentiment(news_id,version,content_hash):
    with _db() as c:
        r=c.execute('SELECT * FROM news_sentiments WHERE news_id=? AND model_version=? AND content_hash=?',(news_id,version,content_hash)).fetchone()
        return dict(r) if r else None

def save_sentiment(news_id,version,content_hash,result):
    keys=['label','positive_prob','neutral_prob','negative_prob','confidence','sentiment_score','impact_score','severity']
    with _db() as c:
        c.execute('INSERT OR REPLACE INTO news_sentiments (news_id,model_version,content_hash,'+','.join(keys)+',analyzed_at) VALUES ('+','.join('?' for _ in range(12))+')',[news_id,version,content_hash,*[result[k] for k in keys],_now()])

def save_alert(news_id,symbol,result):
    if result['severity'] not in {'HIGH','CRITICAL'}: return
    with _db() as c:
        return c.execute('INSERT INTO news_alerts(news_id,symbol,severity,message,created_at) VALUES (?,?,?,?,?) ON CONFLICT(news_id) DO NOTHING',(news_id,symbol,result['severity'],'Tin có tác động cảm xúc cao; không phải dự báo giá.',_now())).rowcount > 0

def articles(symbols,limit=5000):
    if not symbols:return []
    with _db() as c:
        return _rows(c.execute('SELECT * FROM news_articles WHERE symbol IN ('+','.join('?' for _ in symbols)+') ORDER BY datetime(published_at) DESC LIMIT ?',[*symbols,min(max(int(limit),1),5000)]).fetchall())

def article(news_id):
    with _db() as c:
        r=c.execute('SELECT * FROM news_articles WHERE id=?',(news_id,)).fetchone()
        return dict(r) if r else None

def alerts(symbols):
    if not symbols:return []
    with _db() as c:
        return _rows(c.execute('SELECT * FROM news_alerts WHERE symbol IN ('+','.join('?' for _ in symbols)+') ORDER BY created_at DESC LIMIT 100',symbols).fetchall())

def mark_read(alert_id):
    with _db() as c:return c.execute('UPDATE news_alerts SET is_read=1 WHERE id=?',(alert_id,)).rowcount>0

def sentiment_for_content(version,content_hash):
    with _db() as c:
        row=c.execute('SELECT * FROM news_sentiments WHERE model_version=? AND content_hash=? LIMIT 1',(version,content_hash)).fetchone()
        return dict(row) if row else None


def find_article(source,external_id,symbol):
    with _db() as c:
        row=c.execute('SELECT id FROM news_articles WHERE source=? AND external_id=? AND symbol=?',(source,external_id,symbol)).fetchone()
        return dict(row) if row else None


def store_catalog(items):
    return ingest_catalog(items)


def catalog():
    with _db() as c:return [json.loads(r['payload']) for r in c.execute('SELECT payload FROM news_rss_catalog').fetchall()]

def record_success(provider):
    with _db() as c:c.execute('INSERT OR REPLACE INTO news_refresh_state VALUES (?,?)',(provider,_now()))

def last_success(provider):
    with _db() as c:
        r=c.execute('SELECT last_success FROM news_refresh_state WHERE provider=?',(provider,)).fetchone()
        return r['last_success'] if r else None


def feed_state(feed_id):
    with _db() as c:
        row=c.execute('SELECT payload FROM news_feed_state WHERE feed_id=?',(feed_id,)).fetchone()
        return json.loads(row['payload']) if row else {}


def save_feed_state(feed_id, value):
    with _db() as c:
        c.execute('INSERT INTO news_feed_state VALUES (?,?) ON CONFLICT(feed_id) DO UPDATE SET payload=excluded.payload',(feed_id,json.dumps(value,ensure_ascii=False)))


def collection_lock(owner, ttl=120):
    import time
    with _db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT owner,expires FROM news_collection_lock WHERE id=1').fetchone()
        if row and row['expires']>time.time() and row['owner']!=owner:return False
        if row and row['expires']<=time.time():c.execute("UPDATE news_collection_runs SET status='interrupted',finished_at=? WHERE id=? AND status='running'",(_now(),row['owner']))
        c.execute('INSERT INTO news_collection_lock VALUES (1,?,?) ON CONFLICT(id) DO UPDATE SET owner=excluded.owner,expires=excluded.expires',(owner,time.time()+ttl))
        return True


def renew_collection(owner,ttl=120):
    import time
    with _db() as c:return c.execute('UPDATE news_collection_lock SET expires=? WHERE id=1 AND owner=?',(time.time()+ttl,owner)).rowcount==1


def release_collection(owner):
    with _db() as c:c.execute('DELETE FROM news_collection_lock WHERE id=1 AND owner=?',(owner,))


def collection_running():
    import time
    with _db() as c:return c.execute('SELECT 1 FROM news_collection_lock WHERE id=1 AND expires>?',(time.time(),)).fetchone() is not None


def start_run(run_id,trigger):
    with _db() as c:c.execute("INSERT INTO news_collection_runs(id,trigger,started_at,status) VALUES (?,?,?,'running')",(run_id,trigger,_now()))


def finish_run(run_id,status,payload):
    with _db() as c:c.execute('UPDATE news_collection_runs SET status=?,finished_at=?,payload=? WHERE id=?',(status,_now(),json.dumps(payload,ensure_ascii=False),run_id))


def recent_runs(limit=10):
    with _db() as c:
        rows=c.execute('SELECT * FROM news_collection_runs ORDER BY rowid DESC LIMIT ?',(limit,)).fetchall()
        return [dict(r,**{'result':json.loads(r['payload'])}) for r in rows]


def scheduler_state(value=None):
    with _db() as c:
        if value is not None:c.execute('INSERT INTO news_scheduler_state VALUES (1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(json.dumps(value,ensure_ascii=False),))
        row=c.execute('SELECT payload FROM news_scheduler_state WHERE id=1').fetchone()
        state=json.loads(row['payload']) if row else {}
        if state.get('enabled') and state.get('heartbeat_at'):
            try:
                age=(datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))-datetime.fromisoformat(state['heartbeat_at'])).total_seconds()
                if age>20:state=dict(state,enabled=False,next_run_at=None,reason='scheduler_heartbeat_expired')
            except (ValueError,TypeError):state=dict(state,enabled=False,next_run_at=None)
        return state


def catalog_count():
    with _db() as c:return c.execute('SELECT count(*) FROM news_rss_catalog').fetchone()[0]


def title_identity(title):
    import re,unicodedata,html
    # Keep accents and numbers: no fuzzy company-based merging.
    text=unicodedata.normalize('NFC',html.unescape(str(title))).casefold()
    return re.sub(r'\s+',' ',text).strip()


def ingest_catalog(items):
    from services.news_urls import canonical_url
    from services.news_impact_service import parse_time
    stats={'catalog_new':0,'url_duplicates':0,'cross_source_duplicates':0,'title_candidates':0}
    with _db() as c:
        known={r['url_key']:json.loads(r['payload']) for r in c.execute('SELECT * FROM news_rss_catalog')}
        by_title={}
        for key,row in known.items():by_title.setdefault(title_identity(row.get('title','')),[]).append((key,row))
        aliases={r['url_key']:r['canonical_key'] for r in c.execute('SELECT url_key,canonical_key FROM news_url_aliases')}
        for item in items:
            try:key=canonical_url(item.get('url'))
            except ValueError:continue
            row=dict(item,original_url=item.get('original_url') or item.get('url'),canonical_id=aliases.get(key,key))
            title=title_identity(row.get('title',''))
            if key in aliases:stats['url_duplicates']+=1;continue
            if key in known:
                stats['url_duplicates']+=1
                old=known[key]
                row['provenance']=old.get('provenance',[])
            else:
                duplicate=None
                for other_key,other in by_title.get(title,[]):
                    if other.get('source')==row.get('source'):continue
                    try:near=abs((parse_time(row['published_at'])-parse_time(other['published_at'])).total_seconds())<=86400
                    except (ValueError,KeyError):near=False
                    if near and len(title)>=30:
                        left,right=title_identity(row.get('summary','')),title_identity(other.get('summary',''))
                        if len(left)>=80 and left==right:duplicate=(other_key,other);break
                        row['possible_duplicate_of']=other_key
                        stats['title_candidates']+=1
                if duplicate:
                    target,other=duplicate
                    provenance=other.setdefault('provenance',[])
                    if not any(x.get('url')==row['url'] for x in provenance):provenance.append({'url':row['url'],'source':row['source'],'title':row['title']})
                    c.execute('UPDATE news_rss_catalog SET payload=? WHERE url_key=?',(json.dumps(other,ensure_ascii=False),target))
                    c.execute('INSERT OR IGNORE INTO news_url_aliases VALUES (?,?,?)',(key,target,'exact_title_and_summary_within_24h'))
                    aliases[key]=target;stats['cross_source_duplicates']+=1;continue
                stats['catalog_new']+=1
                by_title.setdefault(title,[]).append((key,row))
            known[key]=row
            c.execute('INSERT INTO news_rss_catalog VALUES (?,?) ON CONFLICT(url_key) DO UPDATE SET payload=excluded.payload',(key,json.dumps(row,ensure_ascii=False)))
    return stats
