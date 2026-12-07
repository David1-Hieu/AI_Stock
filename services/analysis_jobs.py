"""Durable analysis registration and one background FHSC worker per SQLite DB."""
import atexit,hashlib,json,logging,math,numbers,os,re,sqlite3,threading,time,uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from database import get_db_path
from services.news_scheduler import ProcessFileLock

LOGGER=logging.getLogger(__name__)
VN=ZoneInfo("Asia/Ho_Chi_Minh")
ROOT=Path(__file__).resolve().parents[1]
ACTIVE={"queued","running"}
CRITICAL={"technical","fundamental","scoring","bank_metrics","bank_income","bank_balance","bank_cash_flow"}
_MANAGERS={};_GUARD=threading.Lock()

def now():return datetime.now(VN).isoformat(timespec="milliseconds")
def clean(value):
    if isinstance(value,dict):return {str(k):clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [clean(v) for v in value]
    if isinstance(value,float):return value if math.isfinite(value) else None
    if hasattr(value,"item"):return clean(value.item())
    if hasattr(value,"isoformat"):return value.isoformat()
    return value

def encode(value):return json.dumps(clean(value),ensure_ascii=False,allow_nan=False,default=str)
def decode(value):return json.loads(value) if value else None

@contextmanager
def connection(path=None):
    conn=sqlite3.connect(str(path or get_db_path()),timeout=30);conn.row_factory=sqlite3.Row;conn.execute("PRAGMA busy_timeout=30000")
    try:yield conn;conn.commit()
    except Exception:conn.rollback();raise
    finally:conn.close()

def initialize(path=None):
    with connection(path) as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS analysis_jobs (
                id TEXT PRIMARY KEY, cache_key TEXT NOT NULL, symbol TEXT NOT NULL,
                params_json TEXT NOT NULL, state TEXT NOT NULL,
                technical_state TEXT NOT NULL DEFAULT 'pending',
                financial_state TEXT NOT NULL DEFAULT 'pending',
                technical_json TEXT, result_json TEXT, errors_json TEXT NOT NULL DEFAULT '{}',
                price_date TEXT, financial_periods_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT,
                owner TEXT, heartbeat REAL, request_id TEXT, revision INTEGER NOT NULL DEFAULT 1
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_analysis_jobs_active
                ON analysis_jobs(cache_key) WHERE state IN ('queued','running');
            CREATE INDEX IF NOT EXISTS idx_analysis_jobs_key ON analysis_jobs(cache_key,created_at DESC);
            CREATE TABLE IF NOT EXISTS analysis_successes (
                cache_key TEXT PRIMARY KEY, job_id TEXT NOT NULL
            );
        """)

def parameters(chart_days=90):
    days=max(30,min(int(chart_days),240))
    fingerprint=hashlib.sha256()
    for name in ("scoring_config.json","recommendation_config.json","valuation_statement_evidence.json"):
        path=ROOT/"config"/name
        if path.exists():fingerprint.update(path.read_bytes())
    return {"chart_days":days,"market_source":os.getenv("MARKET_DATA_SOURCE","dnse").strip().lower(),"financial_source":os.getenv("FUNDAMENTAL_DATA_SOURCE","").strip().lower(),"analysis_version":"durable-v1","configuration_sha256":fingerprint.hexdigest()}

def cache_key(symbol,params):return hashlib.sha256(encode([symbol,params]).encode()).hexdigest()

def symbol_code(value):
    code=str(value or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9._-]{1,12}",code):raise ValueError("Mã cổ phiếu không hợp lệ")
    return code

def register(symbol,chart_days=90,*,refresh=False,request_id=None,path=None):
    symbol=symbol_code(symbol);params=parameters(chart_days);key=cache_key(symbol,params);initialize(path)
    with connection(path) as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM analysis_jobs WHERE cache_key=? AND state IN ('queued','running') LIMIT 1",(key,)).fetchone()
        if row:return row["id"],False
        row=c.execute("SELECT * FROM analysis_jobs WHERE cache_key=? ORDER BY created_at DESC,rowid DESC LIMIT 1",(key,)).fetchone()
        if row and not refresh and row["state"] == "complete":return row["id"],False
        job_id=uuid.uuid4().hex
        c.execute("INSERT INTO analysis_jobs(id,cache_key,symbol,params_json,state,created_at,request_id) VALUES(?,?,?,?,?,?,?)",(job_id,key,symbol,encode(params),"queued",now(),request_id))
    LOGGER.info("analysis_job registered id=%s symbol=%s request_id=%s",job_id,symbol,request_id)
    return job_id,True

def recover_if_stopped(path=None):
    """A status read may recover a stopped owner, but never starts source work."""
    path=Path(path or get_db_path()).resolve();initialize(path)
    with connection(path) as c:
        if not c.execute("SELECT 1 FROM analysis_jobs WHERE state='running' LIMIT 1").fetchone():return
    lock=ProcessFileLock(str(path)+".analysis-worker.lock")
    if not lock.acquire():return
    try:
        with connection(path) as c:
            rows=c.execute("SELECT * FROM analysis_jobs WHERE state='running'").fetchall()
            for row in rows:
                errors=decode(row["errors_json"]) or {};errors["worker"]="Bị gián đoạn: tiến trình phân tích trước đã dừng. Có thể thử lại."
                c.execute("UPDATE analysis_jobs SET state='interrupted',technical_state=CASE WHEN technical_state='running' THEN 'interrupted' ELSE technical_state END,financial_state=CASE WHEN financial_state='running' THEN 'interrupted' ELSE financial_state END,errors_json=?,finished_at=?,revision=revision+1 WHERE id=? AND state='running'",(encode(errors),now(),row["id"]))
    finally:lock.release()

def _view(c,row,revision=None):
    row=dict(row)
    job={k:v for k,v in row.items() if not k.endswith('_json') and k!='cache_key'}
    job["params"]=decode(row["params_json"]);job["errors"]=decode(row["errors_json"]);job["financial_periods"]=decode(row["financial_periods_json"])
    if revision is not None and int(revision)==row["revision"]:return {"success":True,"unchanged":True,"job":job}
    good=c.execute("SELECT j.* FROM analysis_successes s JOIN analysis_jobs j ON j.id=s.job_id WHERE s.cache_key=?",(row["cache_key"],)).fetchone()
    last=None
    if good:last={"job_id":good["id"],"analyzed_at":good["finished_at"],"price_date":good["price_date"],"financial_periods":decode(good["financial_periods_json"]),"result":decode(good["result_json"])}
    result=decode(row["result_json"])
    # Refresh display-only monitor data from local SQLite, never the source gateway.
    if result and result.get("technical",{}).get("last_date"):
        from database import use_database
        from monitoring.five_day_analyzer import analyze_symbol
        db_path=c.execute("PRAGMA database_list").fetchone()[2]
        with use_database(db_path):result["monitor"]=analyze_symbol(row["symbol"],analysis_date=result["technical"]["last_date"])
    view={"success":True,"job":job,"technical_result":decode(row["technical_json"]),"result":result,"last_success":last}
    from agent.analysis_chat import freeze_view
    view["chat_context_id"]=freeze_view(c,view)
    return view

def read_job(job_id,*,revision=None,path=None):
    initialize(path)
    with connection(path) as c:
        row=c.execute("SELECT * FROM analysis_jobs WHERE id=?",(job_id,)).fetchone()
        return _view(c,row,revision) if row else None

def read_symbol(symbol,chart_days=90,*,path=None):
    symbol=symbol_code(symbol);params=parameters(chart_days);initialize(path)
    with connection(path) as c:
        row=c.execute("SELECT * FROM analysis_jobs WHERE cache_key=? ORDER BY created_at DESC,rowid DESC LIMIT 1",(cache_key(symbol,params),)).fetchone()
        return _view(c,row) if row else {"success":True,"job":None,"symbol":symbol,"params":params}

def recent(limit=6,path=None):
    initialize(path)
    with connection(path) as c:
        rows=c.execute("SELECT j.* FROM analysis_jobs j WHERE j.rowid=(SELECT j2.rowid FROM analysis_jobs j2 WHERE j2.cache_key=j.cache_key ORDER BY j2.created_at DESC,j2.rowid DESC LIMIT 1) ORDER BY j.created_at DESC,j.rowid DESC LIMIT ?",(min(max(int(limit),1),20),)).fetchall()
    return [{"id":r["id"],"symbol":r["symbol"],"params":decode(r["params_json"]),"state":r["state"],"price_date":r["price_date"],"analyzed_at":r["finished_at"],"financial_periods":decode(r["financial_periods_json"])} for r in rows]

def financial_periods(bundle):
    f=bundle.get("fundamental") or {};periods=set()
    for name in ("income","bank_income","ratios","quarterly_valuation_ratios"):
        for row in f.get(name) or []:
            if isinstance(row,dict):
                period=row.get("period") or row.get("year")
                if period is not None:periods.add(str(period))
    return sorted(periods,reverse=True)

class AnalysisWorker:
    def __init__(self,app,path):
        self.app=app;self.path=Path(path);self.owner=str(os.getpid())+":"+uuid.uuid4().hex
        self.lock=ProcessFileLock(str(self.path)+".analysis-worker.lock")
        self.stop_event=threading.Event();self.wake=threading.Event();self.ready=threading.Event()
        self.thread=threading.Thread(target=self.run,name="analysis-worker",daemon=True)
        initialize(self.path)
    def start(self):self.thread.start();self.ready.wait(1);return self
    def recover(self):
        # Acquiring the OS lock proves no other live worker owns these runs.
        with connection(self.path) as c:
            rows=c.execute("SELECT * FROM analysis_jobs WHERE state='running'").fetchall()
            for row in rows:
                errors=decode(row["errors_json"]) or {};errors["worker"]="Bị gián đoạn: tiến trình phân tích trước đã dừng. Có thể thử lại."
                c.execute("UPDATE analysis_jobs SET state='interrupted',technical_state=CASE WHEN technical_state='running' THEN 'interrupted' ELSE technical_state END,financial_state=CASE WHEN financial_state='running' THEN 'interrupted' ELSE financial_state END,errors_json=?,finished_at=?,revision=revision+1 WHERE id=? AND state='running'",(encode(errors),now(),row["id"]))
                LOGGER.warning("analysis_job interrupted id=%s previous_owner=%s",row["id"],row["owner"])
    def claim(self):
        with connection(self.path) as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM analysis_jobs WHERE state='queued' ORDER BY created_at,rowid LIMIT 1").fetchone()
            if not row:return None
            c.execute("UPDATE analysis_jobs SET state='running',technical_state='running',owner=?,started_at=?,heartbeat=?,revision=revision+1 WHERE id=? AND state='queued'",(self.owner,now(),time.time(),row["id"]))
            return dict(row)
    def update(self,job_id,**values):
        allowed={"state","technical_state","financial_state","technical_json","result_json","errors_json","price_date","financial_periods_json","finished_at"}
        assert values.keys()<=allowed
        with connection(self.path) as c:
            c.execute("UPDATE analysis_jobs SET "+','.join(k+'=?' for k in values)+",revision=revision+1 WHERE id=? AND owner=? AND state='running'",list(values.values())+[job_id,self.owner])
    def heartbeat(self,job_id,done):
        while not done.wait(3):
            with connection(self.path) as c:c.execute("UPDATE analysis_jobs SET heartbeat=? WHERE id=? AND owner=? AND state='running'",(time.time(),job_id,self.owner))
    def execute(self,job):
        from database import use_database
        from flask import g
        from services.symbol_validation_service import validate_analysis_symbol
        from services.analysis_service import build_technical_bundle,get_analysis_bundle
        from services.analysis_snapshot_service import persist_analysis_bundle
        from screening.scoring_engine import score_stock
        job_id=job["id"];symbol=job["symbol"];params=decode(job["params_json"]);errors={};technical=None;chart=[]
        done=threading.Event();heartbeat=threading.Thread(target=self.heartbeat,args=(job_id,done),daemon=True);heartbeat.start()
        LOGGER.info("analysis_job start id=%s symbol=%s request_id=%s",job_id,symbol,job["request_id"])
        try:
            with use_database(self.path),self.app.test_request_context('/internal/analysis-jobs/'+job_id):
                g.request_id=job["request_id"];g.analysis_job_id=job_id
                # A registered run is fresh; only status reads reuse the durable result.
                # Keep the gateway cache on g to share each report within this run.
                g.force_finance_refresh=True
                meta=validate_analysis_symbol(symbol)
                if not meta.get("valid"):
                    self.update(job_id,state="failed",technical_state="failed",financial_state="blocked",errors_json=encode({"validation":meta.get("message") or "Chưa xác thực được mã","reason":meta.get("reason"),"upstream_status":meta.get("upstream_status"),"error_type":meta.get("error_type"),"source_diagnostics":meta.get("source_diagnostics"),"trace_id":job["request_id"]}),finished_at=now());return
                try:
                    technical,chart=build_technical_bundle(symbol,chart_days=params["chart_days"])
                    phase={"success":True,"symbol":symbol,"technical":technical,"chart":chart,"fundamental":None,"scoring":score_stock(symbol,technical,None),"monitor":None,"errors":{},"scope":"technical"}
                    self.update(job_id,technical_state="complete",technical_json=encode(phase),price_date=technical.get("last_date"))
                except Exception as exc:
                    errors["technical"]="Không tải được giá ("+type(exc).__name__+")"
                    self.update(job_id,technical_state="failed",errors_json=encode(errors))
                LOGGER.info("analysis_job phase id=%s symbol=%s phase=technical status=%s",job_id,symbol,"complete" if technical else "failed")
                self.update(job_id,financial_state="running")
                bundle=get_analysis_bundle(symbol,chart_days=params["chart_days"],technical_bundle=(technical,chart))
                bundle["symbol_meta"]={"symbol":symbol,"exists":True,"is_bank":bool(meta.get("is_bank")),"sector_group":meta.get("sector_group"),"fundamental_mode":meta.get("fundamental_mode")}
                if errors:bundle.setdefault("errors",{}).update(errors)
                late_failures=getattr(g,"financial_errors",[])
                if late_failures and not (bundle.get("errors") or {}).get("fundamental"):
                    bundle.setdefault("errors",{})["fundamental"]="; ".join(str(x.get("table"))+" ("+str(x.get("period"))+"): "+str(x.get("reason")) for x in late_failures)
                score=bundle.get("scoring") or {}
                if score.get("final_score") is None or score.get("available") is False:
                    bundle.setdefault("errors",{}).setdefault("scoring","Chưa đủ dữ liệu hợp lệ để chấm điểm tổng hợp")
                try:bundle["snapshot_persistence"]=persist_analysis_bundle(bundle)
                except Exception:bundle["snapshot_persistence"]={"saved":False,"reason":"snapshot_storage_failed"}
                failures={k:v for k,v in (bundle.get("errors") or {}).items() if k in CRITICAL}
                financial_ok=bool(bundle.get("fundamental") and not any(k!="technical" for k in failures))
                complete=bool(bundle.get("technical") and financial_ok and bundle.get("success") and not failures)
                state="complete" if complete else "partial" if bundle.get("technical") or bundle.get("fundamental") else "failed"
                with connection(self.path) as c:
                    changed=c.execute("UPDATE analysis_jobs SET state=?,financial_state=?,result_json=?,errors_json=?,financial_periods_json=?,finished_at=?,revision=revision+1 WHERE id=? AND owner=? AND state='running'",(state,"complete" if financial_ok else "failed",encode(bundle),encode(bundle.get("errors") or {}),encode(financial_periods(bundle)),now(),job_id,self.owner)).rowcount
                    if changed and complete:c.execute("INSERT INTO analysis_successes(cache_key,job_id) VALUES(?,?) ON CONFLICT(cache_key) DO UPDATE SET job_id=excluded.job_id",(job["cache_key"],job_id))
                LOGGER.info("analysis_job finish id=%s symbol=%s state=%s",job_id,symbol,state)
        except Exception as exc:
            LOGGER.error("analysis_job failed id=%s symbol=%s type=%s",job_id,symbol,type(exc).__name__)
            self.update(job_id,state="partial" if technical else "failed",financial_state="failed",errors_json=encode({**errors,"worker":"Phân tích chưa hoàn tất ("+type(exc).__name__+")"}),finished_at=now())
        finally:done.set();heartbeat.join(timeout=2)
    def run(self):
        try:
            while not self.stop_event.is_set():
                if self.lock.acquire():break
                self.ready.set();self.stop_event.wait(.5)
            if self.stop_event.is_set():return
            self.recover();self.ready.set()
            while not self.stop_event.is_set():
                job=self.claim()
                if job:self.execute(job)
                else:self.wake.wait(.5);self.wake.clear()
        finally:self.ready.set();self.lock.release()
    def stop(self):
        self.stop_event.set();self.wake.set();self.thread.join(timeout=2)
        # Never release a live worker's lock while source I/O is still running.

def start_worker(app,path=None):
    path=Path(path or get_db_path()).resolve();key=(os.getpid(),str(path))
    with _GUARD:
        manager=_MANAGERS.get(key)
        if manager is None or not manager.thread.is_alive():manager=_MANAGERS[key]=AnalysisWorker(app,path).start()
    return manager

def stop_workers():
    for manager in list(_MANAGERS.values()):manager.stop()
    for key,manager in list(_MANAGERS.items()):
        if not manager.thread.is_alive():_MANAGERS.pop(key,None)

atexit.register(stop_workers)
