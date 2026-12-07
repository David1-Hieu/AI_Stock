"""SQLite persistence for watchlist, portfolio, monitoring and AI history."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Bind a worker to its registered DB without mutating process environment.
from contextvars import ContextVar
_DATABASE_OVERRIDE = ContextVar("stock_database_override", default=None)

@contextmanager
def use_database(path):
    token=_DATABASE_OVERRIDE.set(Path(path).resolve())
    try:yield
    finally:_DATABASE_OVERRIDE.reset(token)



def get_db_path() -> Path:
    override=_DATABASE_OVERRIDE.get()
    if override is not None:return override
    configured = os.getenv("STOCK_ANALYZE_DB")
    if configured:
        return Path(configured).expanduser().resolve()
    path = PROJECT_ROOT / "data" / "stock_analyze.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path(), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def _db():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def _rows(rows: Iterable[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(row) for row in rows]


def init_db() -> Path:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL UNIQUE,
                note TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL UNIQUE,
                quantity REAL NOT NULL DEFAULT 0,
                avg_cost REAL NOT NULL DEFAULT 0,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                rsi REAL,
                macd REAL,
                macd_signal REAL,
                ema20 REAL,
                ema50 REAL,
                ema200 REAL,
                technical_score REAL,
                fundamental_score REAL,
                valuation_score REAL,
                risk_score REAL,
                final_score REAL,
                is_benchmark INTEGER NOT NULL DEFAULT 0,
                captured_at TEXT NOT NULL,
                UNIQUE(symbol, trade_date)
            );

            CREATE TABLE IF NOT EXISTS recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                analysis_date TEXT NOT NULL,
                window_sessions INTEGER NOT NULL DEFAULT 5,
                action TEXT NOT NULL,
                confidence TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(symbol, analysis_date, window_sessions)
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                page TEXT DEFAULT '',
                symbol TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS instruments (
                symbol TEXT PRIMARY KEY,
                name TEXT DEFAULT '',
                instrument_type TEXT NOT NULL DEFAULT 'STOCK',
                exchange TEXT DEFAULT '',
                sector TEXT DEFAULT '',
                is_bank INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                source TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_prices (
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                source TEXT DEFAULT '',
                captured_at TEXT NOT NULL,
                PRIMARY KEY(symbol, trade_date)
            );

            CREATE TABLE IF NOT EXISTS technical_snapshots (
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                rsi REAL,
                macd REAL,
                macd_signal REAL,
                macd_hist REAL,
                ema20 REAL,
                ema50 REAL,
                ema200 REAL,
                bb_upper REAL,
                bb_mid REAL,
                bb_lower REAL,
                technical_score REAL,
                technical_version TEXT NOT NULL DEFAULT 'technical-v1',
                captured_at TEXT NOT NULL,
                PRIMARY KEY(symbol, trade_date, technical_version)
            );

            CREATE TABLE IF NOT EXISTS scoring_snapshots (
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                fundamental_score REAL,
                valuation_score REAL,
                technical_score REAL,
                risk_score REAL,
                final_score REAL,
                grade TEXT,
                eligible INTEGER,
                scoring_mode TEXT,
                scoring_version TEXT NOT NULL DEFAULT '2.0',
                scoring_profile_version TEXT NOT NULL DEFAULT 'generic-v2',
                payload_json TEXT DEFAULT '{}',
                captured_at TEXT NOT NULL,
                PRIMARY KEY(symbol, trade_date, scoring_profile_version)
            );

            CREATE INDEX IF NOT EXISTS idx_daily_prices_symbol_date
                ON daily_prices(symbol, trade_date DESC);

            CREATE INDEX IF NOT EXISTS idx_technical_snapshots_symbol_date
                ON technical_snapshots(symbol, trade_date DESC);

            CREATE INDEX IF NOT EXISTS idx_scoring_snapshots_symbol_date
                ON scoring_snapshots(symbol, trade_date DESC);
            """
        )
    # Price metadata is separate from point-in-time analysis and its revisions.
    with _db() as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(daily_prices)")}
        for column in ("price_unit", "adjustment_basis", "session_status"):
            if column not in columns:
                conn.execute(f"ALTER TABLE daily_prices ADD COLUMN {column} TEXT")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS price_refresh_state (
                symbol TEXT PRIMARY KEY, attempted_at TEXT, succeeded_at TEXT,
                result_json TEXT NOT NULL DEFAULT '{}'
            );
            CREATE TABLE IF NOT EXISTS analysis_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
                symbol TEXT NOT NULL, trade_date TEXT NOT NULL,
                analyzed_at TEXT NOT NULL, fingerprint TEXT NOT NULL UNIQUE,
                payload_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_analysis_revisions_symbol
                ON analysis_revisions(symbol, trade_date DESC, id DESC);
        """)
    from database.news import init_news_db
    init_news_db()
    return path


# ---------- Watchlist ----------
def get_watchlist() -> List[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at DESC, symbol").fetchall()
    return _rows(rows)


def add_watchlist(symbol: str, note: str = "") -> Dict[str, Any]:
    init_db()
    symbol = symbol.upper().strip()
    now = _now()
    with _db() as conn:
        conn.execute(
            """INSERT INTO watchlist(symbol, note, status, added_at)
               VALUES(?, ?, 'ACTIVE', ?)
               ON CONFLICT(symbol) DO UPDATE SET note=excluded.note, status='ACTIVE'""",
            (symbol, note.strip(), now),
        )
        row = conn.execute("SELECT * FROM watchlist WHERE symbol=?", (symbol,)).fetchone()
    return dict(row) if row else {"symbol": symbol}


def remove_watchlist(symbol: str) -> bool:
    init_db()
    with _db() as conn:
        cur = conn.execute("DELETE FROM watchlist WHERE symbol=?", (symbol.upper().strip(),))
    return cur.rowcount > 0


# ---------- Portfolio ----------
def get_holdings() -> List[Dict[str, Any]]:
    """Return holdings with current price sourced from Database v2 daily_prices."""
    init_db()
    with _db() as conn:
        rows = conn.execute(
            """
            SELECT h.*,
                   p.close AS current_price,
                   p.trade_date AS price_date
            FROM holdings h
            LEFT JOIN daily_prices p
              ON p.symbol = h.symbol
             AND p.trade_date = (
                SELECT MAX(p2.trade_date)
                FROM daily_prices p2
                WHERE p2.symbol = h.symbol
             )
            ORDER BY h.symbol
            """
        ).fetchall()
    result = _rows(rows)
    for item in result:
        avg = item.get("avg_cost") or 0
        current = item.get("current_price")
        item["pl_percent"] = (
            ((current / avg - 1) * 100)
            if current is not None and avg
            else None
        )
    return result

def get_all_holdings() -> List[Dict[str, Any]]:
    return get_holdings()


def get_portfolio() -> List[Dict[str, Any]]:
    return get_holdings()


def upsert_holding(symbol: str, quantity: float, avg_cost: float, note: str = "") -> Dict[str, Any]:
    init_db()
    symbol = symbol.upper().strip()
    now = _now()
    with _db() as conn:
        conn.execute(
            """INSERT INTO holdings(symbol, quantity, avg_cost, note, created_at, updated_at)
               VALUES(?, ?, ?, ?, ?, ?)
               ON CONFLICT(symbol) DO UPDATE SET
                 quantity=excluded.quantity,
                 avg_cost=excluded.avg_cost,
                 note=excluded.note,
                 updated_at=excluded.updated_at""",
            (symbol, float(quantity), float(avg_cost), note.strip(), now, now),
        )
        row = conn.execute("SELECT * FROM holdings WHERE symbol=?", (symbol,)).fetchone()
    return dict(row) if row else {"symbol": symbol}


def remove_holding(symbol: str) -> bool:
    init_db()
    with _db() as conn:
        cur = conn.execute("DELETE FROM holdings WHERE symbol=?", (symbol.upper().strip(),))
    return cur.rowcount > 0


# ---------- Daily snapshots ----------
def upsert_snapshot(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    fields = [
        "symbol", "trade_date", "open", "high", "low", "close", "volume",
        "rsi", "macd", "macd_signal", "ema20", "ema50", "ema200",
        "technical_score", "fundamental_score", "valuation_score", "risk_score", "final_score",
        "is_benchmark", "captured_at",
    ]
    values = [snapshot.get(k) for k in fields]
    placeholders = ",".join("?" for _ in fields)
    updates = ",".join(f"{k}=excluded.{k}" for k in fields[2:])
    with _db() as conn:
        conn.execute(
            f"""INSERT INTO daily_snapshots({','.join(fields)}) VALUES({placeholders})
                ON CONFLICT(symbol, trade_date) DO UPDATE SET {updates}""",
            values,
        )
        row = conn.execute(
            "SELECT * FROM daily_snapshots WHERE symbol=? AND trade_date=?",
            (snapshot.get("symbol"), snapshot.get("trade_date")),
        ).fetchone()
    return dict(row) if row else snapshot


def get_snapshots(symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        rows = conn.execute(
            """SELECT * FROM daily_snapshots WHERE symbol=?
               ORDER BY trade_date DESC LIMIT ?""",
            (symbol.upper().strip(), int(limit)),
        ).fetchall()
    return list(reversed(_rows(rows)))


def get_latest_snapshot(symbol: str) -> Optional[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM daily_snapshots WHERE symbol=? ORDER BY trade_date DESC LIMIT 1",
            (symbol.upper().strip(),),
        ).fetchone()
    return dict(row) if row else None


# ---------- Recommendations ----------
def save_recommendation(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    symbol = str(payload.get("symbol", "")).upper().strip()
    analysis_date = str(payload.get("analysis_date") or payload.get("end_date") or "")
    window = int(payload.get("window_sessions", 5))
    action = str(payload.get("system_action") or payload.get("action") or "WATCH")
    confidence = str(payload.get("confidence") or "LOW")
    now = _now()
    serialized = json.dumps(payload, ensure_ascii=False)
    with _db() as conn:
        previous = conn.execute("SELECT * FROM recommendations WHERE symbol=? AND analysis_date=? AND window_sessions=?", (symbol,analysis_date,window)).fetchone()
        if previous: _archive_revision(conn,"recommendation",dict(previous),"analysis_date","created_at")
        _archive_revision(conn,"recommendation",{"symbol":symbol,"analysis_date":analysis_date,"created_at":now,"payload_json":serialized},"analysis_date","created_at")
        conn.execute(
            """INSERT INTO recommendations(symbol, analysis_date, window_sessions, action, confidence, payload_json, created_at)
               VALUES(?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(symbol, analysis_date, window_sessions) DO UPDATE SET
                 action=excluded.action,
                 confidence=excluded.confidence,
                 payload_json=excluded.payload_json,
                 created_at=excluded.created_at""",
            (symbol, analysis_date, window, action, confidence, serialized, now),
        )
        row = conn.execute(
            """SELECT * FROM recommendations
               WHERE symbol=? AND analysis_date=? AND window_sessions=?""",
            (symbol, analysis_date, window),
        ).fetchone()
    result = dict(row) if row else {}
    result["payload"] = payload
    result.pop("payload_json", None)
    return result


def get_latest_recommendation(symbol: str) -> Optional[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM recommendations WHERE symbol=? ORDER BY analysis_date DESC, id DESC LIMIT 1",
            (symbol.upper().strip(),),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    try:
        result["payload"] = json.loads(result.pop("payload_json"))
    except Exception:
        result["payload"] = {}
    return result


def list_recommendations(limit: int = 50) -> List[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM recommendations ORDER BY analysis_date DESC, id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    results: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        try:
            item["payload"] = json.loads(item.pop("payload_json"))
        except Exception:
            item["payload"] = {}
        results.append(item)
    return results


# ---------- Chat history ----------
def append_chat(role: str, content: str, page: str = "", symbol: str = "") -> None:
    init_db()
    with _db() as conn:
        conn.execute(
            "INSERT INTO chat_history(role, content, page, symbol, created_at) VALUES(?,?,?,?,?)",
            (role, content, page, symbol.upper().strip(), _now()),
        )


def get_recent_chat(limit: int = 8) -> List[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_history ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return list(reversed(_rows(rows)))


# ---------- Database v2: instruments / market / analysis ----------

def upsert_instrument(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    symbol = str(payload.get("symbol") or "").upper().strip()
    if not symbol:
        raise ValueError("symbol is required")
    now = str(payload.get("updated_at") or _now())

    with _db() as conn:
        conn.execute(
            """
            INSERT INTO instruments(
                symbol, name, instrument_type, exchange, sector,
                is_bank, is_active, source, updated_at
            )
            VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(symbol) DO UPDATE SET
                name=excluded.name,
                instrument_type=excluded.instrument_type,
                exchange=COALESCE(NULLIF(excluded.exchange,''),instruments.exchange),
                sector=excluded.sector,
                is_bank=excluded.is_bank,
                is_active=excluded.is_active,
                source=excluded.source,
                updated_at=excluded.updated_at
            """,
            (
                symbol,
                str(payload.get("name") or ""),
                str(payload.get("instrument_type") or "STOCK").upper(),
                str(payload.get("exchange") or ""),
                str(payload.get("sector") or ""),
                1 if bool(payload.get("is_bank")) else 0,
                1 if payload.get("is_active", True) else 0,
                str(payload.get("source") or ""),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM instruments WHERE symbol=?", (symbol,)).fetchone()
    return dict(row) if row else {"symbol": symbol}


def upsert_daily_price(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    symbol = str(payload.get("symbol") or "").upper().strip()
    trade_date = str(payload.get("trade_date") or "")[:10]
    if not symbol or not trade_date:
        raise ValueError("symbol and trade_date are required")

    with _db() as conn:
        conn.execute(
            """
            INSERT INTO daily_prices(
                symbol, trade_date, open, high, low, close, volume, source, captured_at
            )
            VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(symbol, trade_date) DO UPDATE SET
                open=excluded.open,
                high=excluded.high,
                low=excluded.low,
                close=excluded.close,
                volume=excluded.volume,
                source=excluded.source,
                captured_at=excluded.captured_at
            """,
            (
                symbol,
                trade_date,
                payload.get("open"),
                payload.get("high"),
                payload.get("low"),
                payload.get("close"),
                payload.get("volume"),
                str(payload.get("source") or ""),
                str(payload.get("captured_at") or _now()),
            ),
        )
        conn.execute("UPDATE daily_prices SET price_unit=coalesce(?,price_unit),adjustment_basis=coalesce(?,adjustment_basis),session_status=coalesce(?,session_status) WHERE symbol=? AND trade_date=?",
                     (payload.get("price_unit"),payload.get("adjustment_basis"),payload.get("session_status"),symbol,trade_date))
        row = conn.execute(
            "SELECT * FROM daily_prices WHERE symbol=? AND trade_date=?",
            (symbol, trade_date),
        ).fetchone()
    return dict(row) if row else {**payload, "symbol": symbol, "trade_date": trade_date}


def upsert_daily_prices(rows: Iterable[Dict[str, Any]]) -> int:
    count = 0
    for row in rows:
        upsert_daily_price(row)
        count += 1
    return count


def get_daily_prices(symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM daily_prices
            WHERE symbol=?
            ORDER BY trade_date DESC
            LIMIT ?
            """,
            (symbol.upper().strip(), int(limit)),
        ).fetchall()
    return list(reversed(_rows(rows)))


def get_latest_daily_price(symbol: str) -> Optional[Dict[str, Any]]:
    init_db()
    with _db() as conn:
        row = conn.execute(
            """
            SELECT * FROM daily_prices
            WHERE symbol=?
            ORDER BY trade_date DESC
            LIMIT 1
            """,
            (symbol.upper().strip(),),
        ).fetchone()
    return dict(row) if row else None


def upsert_technical_snapshot(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    symbol = str(payload.get("symbol") or "").upper().strip()
    trade_date = str(payload.get("trade_date") or "")[:10]
    version = str(payload.get("technical_version") or "technical-v1")
    if not symbol or not trade_date:
        raise ValueError("symbol and trade_date are required")

    fields = [
        "symbol", "trade_date", "rsi", "macd", "macd_signal", "macd_hist",
        "ema20", "ema50", "ema200", "bb_upper", "bb_mid", "bb_lower",
        "technical_score", "technical_version", "captured_at",
    ]
    normalized = {
        **payload,
        "symbol": symbol,
        "trade_date": trade_date,
        "technical_version": version,
        "captured_at": str(payload.get("captured_at") or _now()),
    }
    values = [normalized.get(k) for k in fields]
    placeholders = ",".join("?" for _ in fields)
    updates = ",".join(
        f"{k}=excluded.{k}"
        for k in fields
        if k not in {"symbol", "trade_date", "technical_version"}
    )

    with _db() as conn:
        conn.execute(
            f"""
            INSERT INTO technical_snapshots({','.join(fields)})
            VALUES({placeholders})
            ON CONFLICT(symbol, trade_date, technical_version)
            DO UPDATE SET {updates}
            """,
            values,
        )
        row = conn.execute(
            """
            SELECT * FROM technical_snapshots
            WHERE symbol=? AND trade_date=? AND technical_version=?
            """,
            (symbol, trade_date, version),
        ).fetchone()
    return dict(row) if row else normalized


def get_technical_snapshots(
    symbol: str,
    limit: int = 20,
    technical_version: Optional[str] = None,
) -> List[Dict[str, Any]]:
    init_db()
    params: List[Any] = [symbol.upper().strip()]
    where = "symbol=?"
    if technical_version:
        where += " AND technical_version=?"
        params.append(str(technical_version))
    params.append(int(limit))

    with _db() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM technical_snapshots
            WHERE {where}
            ORDER BY trade_date DESC
            LIMIT ?
            """,
            tuple(params),
        ).fetchall()
    return list(reversed(_rows(rows)))


def upsert_scoring_snapshot(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    symbol = str(payload.get("symbol") or "").upper().strip()
    trade_date = str(payload.get("trade_date") or "")[:10]
    profile = str(payload.get("scoring_profile_version") or "generic-v2")
    if not symbol or not trade_date:
        raise ValueError("symbol and trade_date are required")

    serialized = payload.get("payload_json")
    if serialized is None:
        serialized = json.dumps(payload.get("payload") or {}, ensure_ascii=False)
    elif not isinstance(serialized, str):
        serialized = json.dumps(serialized, ensure_ascii=False)

    normalized = {
        **payload,
        "symbol": symbol,
        "trade_date": trade_date,
        "eligible": (
            None if payload.get("eligible") is None
            else (1 if bool(payload.get("eligible")) else 0)
        ),
        "scoring_version": str(payload.get("scoring_version") or "2.0"),
        "scoring_profile_version": profile,
        "payload_json": serialized,
        "captured_at": str(payload.get("captured_at") or _now()),
    }

    fields = [
        "symbol", "trade_date",
        "fundamental_score", "valuation_score", "technical_score", "risk_score",
        "final_score", "grade", "eligible", "scoring_mode",
        "scoring_version", "scoring_profile_version", "payload_json", "captured_at",
    ]
    values = [normalized.get(k) for k in fields]
    placeholders = ",".join("?" for _ in fields)
    updates = ",".join(
        f"{k}=excluded.{k}"
        for k in fields
        if k not in {"symbol", "trade_date", "scoring_profile_version"}
    )

    with _db() as conn:
        previous = conn.execute("SELECT * FROM scoring_snapshots WHERE symbol=? AND trade_date=? AND scoring_profile_version=?", (symbol,trade_date,profile)).fetchone()
        if previous: _archive_revision(conn,"scoring",dict(previous))
        _archive_revision(conn,"scoring",normalized)
        conn.execute(
            f"""
            INSERT INTO scoring_snapshots({','.join(fields)})
            VALUES({placeholders})
            ON CONFLICT(symbol, trade_date, scoring_profile_version)
            DO UPDATE SET {updates}
            """,
            values,
        )
        row = conn.execute(
            """
            SELECT * FROM scoring_snapshots
            WHERE symbol=? AND trade_date=? AND scoring_profile_version=?
            """,
            (symbol, trade_date, profile),
        ).fetchone()

    result = dict(row) if row else normalized
    try:
        result["payload"] = json.loads(result.get("payload_json") or "{}")
    except Exception:
        result["payload"] = {}
    result.pop("payload_json", None)
    return result


def get_latest_scoring_snapshot(
    symbol: str,
    scoring_profile_version: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    init_db()
    params: List[Any] = [symbol.upper().strip()]
    where = "symbol=?"
    if scoring_profile_version:
        where += " AND scoring_profile_version=?"
        params.append(str(scoring_profile_version))

    with _db() as conn:
        row = conn.execute(
            f"""
            SELECT * FROM scoring_snapshots
            WHERE {where}
            ORDER BY trade_date DESC, captured_at DESC
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()

    if not row:
        return None
    result = dict(row)
    try:
        result["payload"] = json.loads(result.get("payload_json") or "{}")
    except Exception:
        result["payload"] = {}
    result.pop("payload_json", None)
    return result


def migrate_legacy_daily_snapshots() -> Dict[str, int]:
    init_db()
    with _db() as conn:
        legacy_rows = conn.execute(
            "SELECT * FROM daily_snapshots ORDER BY trade_date, symbol"
        ).fetchall()

    counts = {"prices": 0, "technical": 0, "scoring": 0, "instruments": 0}

    for raw in legacy_rows:
        row = dict(raw)
        symbol = str(row.get("symbol") or "").upper().strip()
        if not symbol:
            continue

        upsert_instrument({
            "symbol": symbol,
            "instrument_type": "INDEX" if row.get("is_benchmark") else "STOCK",
            "source": "legacy_daily_snapshots",
        })
        counts["instruments"] += 1

        upsert_daily_price({
            "symbol": symbol,
            "trade_date": row.get("trade_date"),
            "open": row.get("open"),
            "high": row.get("high"),
            "low": row.get("low"),
            "close": row.get("close"),
            "volume": row.get("volume"),
            "source": "legacy_daily_snapshots",
            "captured_at": row.get("captured_at") or _now(),
        })
        counts["prices"] += 1

        technical_values = [
            row.get("rsi"), row.get("macd"), row.get("macd_signal"),
            row.get("ema20"), row.get("ema50"), row.get("ema200"),
            row.get("technical_score"),
        ]
        if any(v is not None for v in technical_values):
            upsert_technical_snapshot({
                "symbol": symbol,
                "trade_date": row.get("trade_date"),
                "rsi": row.get("rsi"),
                "macd": row.get("macd"),
                "macd_signal": row.get("macd_signal"),
                "ema20": row.get("ema20"),
                "ema50": row.get("ema50"),
                "ema200": row.get("ema200"),
                "technical_score": row.get("technical_score"),
                "technical_version": "legacy-v1",
                "captured_at": row.get("captured_at") or _now(),
            })
            counts["technical"] += 1

        score_values = [
            row.get("fundamental_score"), row.get("valuation_score"),
            row.get("technical_score"), row.get("risk_score"),
            row.get("final_score"),
        ]
        if any(v is not None for v in score_values):
            upsert_scoring_snapshot({
                "symbol": symbol,
                "trade_date": row.get("trade_date"),
                "fundamental_score": row.get("fundamental_score"),
                "valuation_score": row.get("valuation_score"),
                "technical_score": row.get("technical_score"),
                "risk_score": row.get("risk_score"),
                "final_score": row.get("final_score"),
                "scoring_mode": "LEGACY",
                "scoring_version": "legacy",
                "scoring_profile_version": "legacy-v1",
                "captured_at": row.get("captured_at") or _now(),
            })
            counts["scoring"] += 1

    return counts


def get_database_v2_status() -> Dict[str, Any]:
    init_db()
    with _db() as conn:
        table_names = [
            "instruments",
            "daily_prices",
            "technical_snapshots",
            "scoring_snapshots",
            "daily_snapshots",
            "recommendations",
            "watchlist",
            "holdings",
            "chat_history",
        ]
        result: Dict[str, Any] = {"db_path": str(get_db_path()), "tables": {}}
        for name in table_names:
            count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            result["tables"][name] = int(count)
    return result


# ---------------------------------------------------------------------------
# Database v2 as-of readers (Phase 5)
# Additive query helpers only; no schema changes.
# ---------------------------------------------------------------------------

def get_daily_prices_as_of(
    symbol: str,
    end_date: Optional[str] = None,
    limit: int = 60,
) -> List[Dict[str, Any]]:
    init_db()
    params: List[Any] = [symbol.upper().strip()]
    where = "symbol=?"
    if end_date:
        where += " AND trade_date<=?"
        params.append(str(end_date)[:10])
    params.append(int(limit))

    with _db() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM daily_prices
            WHERE {where}
            ORDER BY trade_date DESC
            LIMIT ?
            """,
            tuple(params),
        ).fetchall()
    return list(reversed(_rows(rows)))


def get_technical_snapshots_as_of(
    symbol: str,
    end_date: Optional[str] = None,
    limit: int = 60,
    technical_version: Optional[str] = None,
) -> List[Dict[str, Any]]:
    init_db()
    params: List[Any] = [symbol.upper().strip()]
    where = "symbol=?"

    if end_date:
        where += " AND trade_date<=?"
        params.append(str(end_date)[:10])
    if technical_version:
        where += " AND technical_version=?"
        params.append(str(technical_version))

    params.append(int(limit))
    with _db() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM technical_snapshots
            WHERE {where}
            ORDER BY trade_date DESC, captured_at DESC
            LIMIT ?
            """,
            tuple(params),
        ).fetchall()
    return list(reversed(_rows(rows)))


def get_scoring_snapshot_as_of(
    symbol: str,
    end_date: Optional[str] = None,
    scoring_profile_version: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    init_db()
    params: List[Any] = [symbol.upper().strip()]
    where = "symbol=?"

    if end_date:
        where += " AND trade_date<=?"
        params.append(str(end_date)[:10])
    if scoring_profile_version:
        where += " AND scoring_profile_version=?"
        params.append(str(scoring_profile_version))

    with _db() as conn:
        row = conn.execute(
            f"""
            SELECT * FROM scoring_snapshots
            WHERE {where}
            ORDER BY trade_date DESC, captured_at DESC
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()

    if not row:
        return None

    result = dict(row)
    try:
        result["payload"] = json.loads(result.get("payload_json") or "{}")
    except Exception:
        result["payload"] = {}
    result.pop("payload_json", None)
    return result

# ---------------------------------------------------------------------------
# Database v2 compatibility helpers (post-Phase-5 cleanup)
# Legacy daily_snapshots remains available for rollback/migration, but new
# application reads/writes should use Database v2.
# ---------------------------------------------------------------------------

def get_monitor_history_v2(
    symbol: str,
    limit: int = 20,
    technical_version: str = "technical-v1",
) -> List[Dict[str, Any]]:
    """Return DB v2 history in the legacy monitor response shape."""
    init_db()
    symbol = str(symbol or "").upper().strip()
    limit = max(int(limit), 1)

    from services.session_history import closed_rows
    prices = closed_rows(get_daily_prices(symbol, max(limit+10,30)))[-limit:]
    if not prices:
        return []

    start_date = str(prices[0].get("trade_date") or "")[:10]
    end_date = str(prices[-1].get("trade_date") or "")[:10]

    technical_rows = get_technical_snapshots_as_of(
        symbol,
        end_date=end_date,
        limit=max(limit * 3, 60),
        technical_version=technical_version,
    )
    technical_by_date = {
        str(row.get("trade_date") or "")[:10]: row
        for row in technical_rows
        if row.get("trade_date")
    }

    with _db() as conn:
        scoring_rows = conn.execute(
            """
            SELECT * FROM scoring_snapshots
            WHERE symbol=? AND trade_date>=? AND trade_date<=?
            ORDER BY trade_date ASC, captured_at DESC
            """,
            (symbol, start_date, end_date),
        ).fetchall()

    scoring_by_date: Dict[str, Dict[str, Any]] = {}
    scoring_priority: Dict[str, int] = {}
    for raw in scoring_rows:
        row = dict(raw)
        date = str(row.get("trade_date") or "")[:10]
        if not date:
            continue
        profile = str(row.get("scoring_profile_version") or "")
        priority = 0 if profile in {"generic-v2", "bank-v1.1"} else 1
        if date not in scoring_by_date or priority < scoring_priority[date]:
            scoring_by_date[date] = row
            scoring_priority[date] = priority

    result: List[Dict[str, Any]] = []
    is_benchmark = 1 if symbol in {"VNINDEX", "VN30"} else 0

    for price in prices:
        date = str(price.get("trade_date") or "")[:10]
        tech = technical_by_date.get(date, {})
        scoring = scoring_by_date.get(date, {})
        result.append(
            {
                "symbol": symbol,
                "trade_date": date,
                "open": price.get("open"),
                "high": price.get("high"),
                "low": price.get("low"),
                "close": price.get("close"),
                "volume": price.get("volume"),
                "rsi": tech.get("rsi"),
                "macd": tech.get("macd"),
                "macd_signal": tech.get("macd_signal"),
                "ema20": tech.get("ema20"),
                "ema50": tech.get("ema50"),
                "ema200": tech.get("ema200"),
                "technical_score": (
                    scoring.get("technical_score")
                    if scoring.get("technical_score") is not None
                    else tech.get("technical_score")
                ),
                "fundamental_score": scoring.get("fundamental_score"),
                "valuation_score": scoring.get("valuation_score"),
                "risk_score": scoring.get("risk_score"),
                "final_score": scoring.get("final_score"),
                "grade": scoring.get("grade"),
                "eligible": scoring.get("eligible"),
                "scoring_mode": scoring.get("scoring_mode"),
                "scoring_profile_version": scoring.get("scoring_profile_version"),
                "is_benchmark": is_benchmark,
                "source": price.get("source"),
                "price_unit": price.get("price_unit"),
                "adjustment_basis": price.get("adjustment_basis"),
                "session_status": price.get("session_status"),
                "scoring_trade_date": scoring.get("trade_date"),
                "analyzed_at": scoring.get("captured_at"),
                "captured_at": (
                    scoring.get("captured_at")
                    or tech.get("captured_at")
                    or price.get("captured_at")
                ),
            }
        )

    return result


def get_latest_market_snapshot_v2(
    symbol: str,
    technical_version: str = "technical-v1",
) -> Optional[Dict[str, Any]]:
    rows = get_monitor_history_v2(
        symbol,
        limit=1,
        technical_version=technical_version,
    )
    return rows[-1] if rows else None


def upsert_analysis_snapshot_v2(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Persist an Analysis-page snapshot into Database v2 only."""
    init_db()
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot must be a dict")

    symbol = str(snapshot.get("symbol") or "").upper().strip()
    trade_date = str(snapshot.get("trade_date") or "")[:10]
    if not symbol or not trade_date:
        raise ValueError("symbol and trade_date are required")

    upsert_instrument(
        {
            "symbol": symbol,
            "instrument_type": "INDEX" if snapshot.get("is_benchmark") else "STOCK",
            "source": "analysis_page",
        }
    )

    if snapshot.get("close") is not None:
        upsert_daily_price(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "open": snapshot.get("open"),
                "high": snapshot.get("high"),
                "low": snapshot.get("low"),
                "close": snapshot.get("close"),
                "volume": snapshot.get("volume"),
                "price_unit": snapshot.get("price_unit"),
                "adjustment_basis": snapshot.get("adjustment_basis"),
                "session_status": snapshot.get("session_status"),
                "source": str(snapshot.get("source") or "analysis_page"),
                "captured_at": snapshot.get("captured_at") or _now(),
            }
        )

    technical_values = [
        snapshot.get("rsi"),
        snapshot.get("macd"),
        snapshot.get("macd_signal"),
        snapshot.get("ema20"),
        snapshot.get("ema50"),
        snapshot.get("ema200"),
        snapshot.get("technical_score"),
    ]
    if any(value is not None for value in technical_values):
        upsert_technical_snapshot(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "rsi": snapshot.get("rsi"),
                "macd": snapshot.get("macd"),
                "macd_signal": snapshot.get("macd_signal"),
                "macd_hist": snapshot.get("macd_hist"),
                "ema20": snapshot.get("ema20"),
                "ema50": snapshot.get("ema50"),
                "ema200": snapshot.get("ema200"),
                "bb_upper": snapshot.get("bb_upper"),
                "bb_mid": snapshot.get("bb_mid"),
                "bb_lower": snapshot.get("bb_lower"),
                "technical_score": snapshot.get("technical_score"),
                "technical_version": str(
                    snapshot.get("technical_version") or "technical-v1"
                ),
                "captured_at": snapshot.get("captured_at") or _now(),
            }
        )

    scoring_values = [
        snapshot.get("fundamental_score"),
        snapshot.get("valuation_score"),
        snapshot.get("technical_score"),
        snapshot.get("risk_score"),
        snapshot.get("final_score"),
    ]
    if any(value is not None for value in scoring_values):
        mode = str(snapshot.get("scoring_mode") or "ANALYSIS").upper()
        profile = str(
            snapshot.get("scoring_profile_version")
            or ("bank-v1.1" if mode == "BANK" else "analysis-v2")
        )
        upsert_scoring_snapshot(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "fundamental_score": snapshot.get("fundamental_score"),
                "valuation_score": snapshot.get("valuation_score"),
                "technical_score": snapshot.get("technical_score"),
                "risk_score": snapshot.get("risk_score"),
                "final_score": snapshot.get("final_score"),
                "grade": snapshot.get("grade"),
                "eligible": snapshot.get("eligible"),
                "scoring_mode": mode,
                "scoring_version": str(
                    snapshot.get("scoring_version") or "2.0-analysis"
                ),
                "scoring_profile_version": profile,
                "payload": snapshot.get("payload") or {
                    "source": "analysis_page",
                    "symbol": symbol,
                    "trade_date": trade_date,
                    "final_score": snapshot.get("final_score"),
                },
                "captured_at": snapshot.get("captured_at") or _now(),
            }
        )

    return get_latest_market_snapshot_v2(symbol) or {
        "symbol": symbol,
        "trade_date": trade_date,
    }


def _archive_revision(conn, kind, payload, date_key="trade_date", time_key="captured_at"):
    """Append before/after upserts; never rewrite old analysis as backfilled prices."""
    import hashlib
    serialized=json.dumps(payload,ensure_ascii=False,sort_keys=True,default=str)
    fingerprint=hashlib.sha256((kind+serialized).encode()).hexdigest()
    conn.execute("INSERT OR IGNORE INTO analysis_revisions(kind,symbol,trade_date,analyzed_at,fingerprint,payload_json) VALUES(?,?,?,?,?,?)",
                 (kind,payload["symbol"],str(payload.get(date_key) or ""),str(payload.get(time_key) or _now()),fingerprint,serialized))


def get_analysis_revisions(symbol,limit=20):
    init_db()
    with _db() as conn:
        # Existing dated records are real historical analyses, not OHLCV backfill.
        for row in conn.execute("SELECT * FROM scoring_snapshots WHERE symbol=?",(symbol.upper(),)).fetchall():
            data=dict(row)
            exists=conn.execute("SELECT 1 FROM analysis_revisions WHERE kind='scoring' AND symbol=? AND trade_date=? AND analyzed_at=?",(data["symbol"],data["trade_date"],data["captured_at"])).fetchone()
            if not exists:_archive_revision(conn,"scoring",data)
        for row in conn.execute("SELECT * FROM recommendations WHERE symbol=?",(symbol.upper(),)).fetchall():
            data=dict(row)
            exists=conn.execute("SELECT 1 FROM analysis_revisions WHERE kind='recommendation' AND symbol=? AND trade_date=? AND analyzed_at=?",(data["symbol"],data["analysis_date"],data["created_at"])).fetchone()
            if not exists:_archive_revision(conn,"recommendation",data,"analysis_date","created_at")
        rows=conn.execute("SELECT * FROM analysis_revisions WHERE symbol=? ORDER BY analyzed_at DESC,id DESC LIMIT ?",(symbol.upper(),min(max(int(limit),1),100))).fetchall()
    result=[]
    for row in rows:
        item=dict(row);item["payload"]=json.loads(item.pop("payload_json"));result.append(item)
    return result


def get_price_refresh_state(symbol):
    init_db()
    with _db() as conn:
        row=conn.execute("SELECT * FROM price_refresh_state WHERE symbol=?",(symbol.upper(),)).fetchone()
    if not row:return None
    item=dict(row);item["result"]=json.loads(item.pop("result_json"));return item


def save_price_refresh_state(symbol,result,attempted_at,succeeded_at=None):
    init_db()
    with _db() as conn:
        conn.execute("INSERT INTO price_refresh_state(symbol,attempted_at,succeeded_at,result_json) VALUES(?,?,?,?) ON CONFLICT(symbol) DO UPDATE SET attempted_at=excluded.attempted_at,succeeded_at=coalesce(excluded.succeeded_at,price_refresh_state.succeeded_at),result_json=excluded.result_json",
                     (symbol.upper(),attempted_at,succeeded_at,json.dumps(result,ensure_ascii=False)))
