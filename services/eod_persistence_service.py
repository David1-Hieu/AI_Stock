"""Database v2 end-of-day persistence service.

Phase 4 goals:
- MarketDataService is the only market-data entry point.
- Database v2 daily_prices is the canonical price history.
- Technical calculation is local from canonical 520-row DB history.
- Current fundamental data is used only for the latest EOD scoring snapshot.
- Bank scoring keeps bank_metrics / bank-v1.1 routing.
- No historical fundamental/scoring fabrication.
- Safe to rerun because all writes use Database v2 upserts.

Legacy daily_snapshots / Five-Day Analyzer are intentionally not modified here.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

import pandas as pd

import technical
from database import (
    get_daily_prices,
    get_latest_daily_price,
    upsert_daily_price,
    upsert_instrument,
    upsert_scoring_snapshot,
    upsert_technical_snapshot,
)
from screening.scoring_engine import score_stock
from services.market_data_service import INDEX_SYMBOLS, get_market_data_service

LOGGER = logging.getLogger(__name__)

TECHNICAL_VERSION = "technical-v1"
CANONICAL_TECHNICAL_ROWS = int(
    getattr(technical, "CANONICAL_TECHNICAL_HISTORY_ROWS", 520)
)
BENCHMARK_HISTORY_ROWS = 260
INCREMENTAL_FETCH_ROWS = 5


def _normalize_symbol(value: Any) -> str:
    return str(value or "").strip().upper()


def _safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except Exception:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _trade_date(value: Any) -> Optional[str]:
    if value is None:
        return None
    try:
        text = str(pd.to_datetime(value))
    except Exception:
        text = str(value)
    return text[:10] if len(text) >= 10 else None


def _source_label(df: pd.DataFrame) -> str:
    parts = [
        str(df.attrs.get("route") or ""),
        str(df.attrs.get("provider") or ""),
        str(df.attrs.get("provider_detail") or ""),
    ]
    return " | ".join(x for x in parts if x)


def _dataframe_to_price_rows(symbol: str, df: pd.DataFrame) -> List[Dict[str, Any]]:
    symbol = _normalize_symbol(symbol)
    if df is None or df.empty:
        return []

    source = _source_label(df)
    dedup: Dict[str, Dict[str, Any]] = {}

    for item in df.to_dict(orient="records"):
        date = _trade_date(item.get("date"))
        close = _safe_float(item.get("close"))
        if not date or close is None:
            continue
        dedup[date] = {
            "symbol": symbol,
            "trade_date": date,
            "open": _safe_float(item.get("open")),
            "high": _safe_float(item.get("high")),
            "low": _safe_float(item.get("low")),
            "close": close,
            "volume": _safe_float(item.get("volume")),
            "source": source,
            "price_unit": df.attrs.get("price_unit"),
            "adjustment_basis": df.attrs.get("adjustment_basis") or "provider_default:"+source,
        }

    from services.session_history import closed_rows
    return closed_rows([dedup[key] for key in sorted(dedup)])


def _upsert_price_rows(symbol: str, df: pd.DataFrame) -> List[Dict[str, Any]]:
    rows = _dataframe_to_price_rows(symbol, df)
    if not rows:
        raise ValueError(f"No valid EOD rows returned for {symbol}")

    upsert_instrument(
        {
            "symbol": symbol,
            "instrument_type": "INDEX" if symbol in INDEX_SYMBOLS else "STOCK",
            "source": rows[-1].get("source") or "",
        }
    )
    for row in rows:
        upsert_daily_price(row)
    return rows


def ensure_price_history(
    symbol: str,
    *,
    required_rows: int,
    market_service=None,
    incremental_rows: int = INCREMENTAL_FETCH_ROWS,
) -> Dict[str, Any]:
    """Synchronize recent EOD rows and backfill only when history is insufficient/gapped."""
    symbol = _normalize_symbol(symbol)
    if not symbol:
        raise ValueError("symbol must not be empty")

    service = market_service or get_market_data_service()
    required_rows = max(int(required_rows), 1)
    incremental_rows = max(int(incremental_rows), 1)

    before = get_latest_daily_price(symbol)
    recent_df = service.get_ohlcv(symbol, days=incremental_rows, interval="1D")
    recent_rows = _upsert_price_rows(symbol, recent_df)

    stored = get_daily_prices(symbol, required_rows)
    need_full = len(stored) < required_rows

    # If the previous DB latest is older than the earliest incremental row,
    # the project may have missed more sessions than the incremental fetch covers.
    if before and recent_rows:
        previous_date = str(before.get("trade_date") or "")[:10]
        earliest_recent = recent_rows[0]["trade_date"]
        if previous_date and previous_date < earliest_recent:
            need_full = True

    full_fetch = False
    if need_full:
        full_df = service.get_ohlcv(symbol, days=required_rows, interval="1D")
        _upsert_price_rows(symbol, full_df)
        stored = get_daily_prices(symbol, required_rows)
        full_fetch = True

    if not stored:
        raise ValueError(f"No daily_prices available after sync for {symbol}")

    return {
        "symbol": symbol,
        "required_rows": required_rows,
        "stored_rows": len(stored),
        "latest_date": stored[-1]["trade_date"],
        "latest_close": stored[-1]["close"],
        "full_fetch": full_fetch,
        "source": recent_rows[-1].get("source") or "",
    }


def _price_rows_to_dataframe(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    if not rows:
        raise ValueError("daily_prices is empty")

    df = pd.DataFrame(rows).rename(columns={"trade_date": "date"})
    required = ["date", "open", "high", "low", "close", "volume"]
    missing = [name for name in required if name not in df.columns]
    if missing:
        raise ValueError(f"daily_prices missing columns: {missing}")

    df = df[required].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = (
        df.dropna(subset=["date", "open", "high", "low", "close"])
        .sort_values("date")
        .drop_duplicates("date", keep="last")
        .reset_index(drop=True)
    )
    if df.empty:
        raise ValueError("No usable daily_prices rows")
    return df


def build_db_technical_summary(
    symbol: str,
    *,
    price_rows: int = CANONICAL_TECHNICAL_ROWS,
) -> Dict[str, Any]:
    """Compute the same technical summary from Database v2 rather than the network."""
    symbol = _normalize_symbol(symbol)
    rows = get_daily_prices(symbol, max(int(price_rows), CANONICAL_TECHNICAL_ROWS))
    if len(rows) < CANONICAL_TECHNICAL_ROWS:
        raise ValueError(
            f"{symbol} has only {len(rows)} price rows; "
            f"need {CANONICAL_TECHNICAL_ROWS} canonical rows"
        )

    raw_df = _price_rows_to_dataframe(rows)
    indicator_df = technical.compute_indicators(raw_df)
    signals = technical.detect_signals(indicator_df)
    latest = indicator_df.iloc[-1]

    ema50 = _safe_float(latest.get("ema50"))
    ema200 = _safe_float(latest.get("ema200"))
    if ema50 is not None and ema200 is not None:
        trend = "TĂNG" if ema50 > ema200 else "GIẢM" if ema50 < ema200 else "SIDEWAY"
    else:
        trend = "SIDEWAY"

    return {
        "symbol": symbol,
        "days": CANONICAL_TECHNICAL_ROWS,
        "last_price": _safe_float(latest.get("close")),
        "last_date": _trade_date(latest.get("date")),
        "indicators": {
            "rsi": _safe_float(latest.get("rsi")),
            "macd": _safe_float(latest.get("macd")),
            "macd_signal": _safe_float(latest.get("macd_signal")),
            "macd_hist": _safe_float(latest.get("macd_hist")),
            "bb_upper": _safe_float(latest.get("bb_upper")),
            "bb_mid": _safe_float(latest.get("bb_mid")),
            "bb_lower": _safe_float(latest.get("bb_lower")),
            "ema20": _safe_float(latest.get("ema20")),
            "ema50": _safe_float(latest.get("ema50")),
            "ema200": _safe_float(latest.get("ema200")),
            "volume_ma20": _safe_float(latest.get("volume_ma20")),
        },
        "signals": signals,
        "trend": trend,
    }


def _load_fundamental(symbol: str) -> Dict[str, Any]:
    try:
        from analysis.fundamental import get_fundamental_summary  # type: ignore
    except Exception:
        from fundamental import get_fundamental_summary  # type: ignore
    return get_fundamental_summary(symbol)


def _enrich_bank_metrics(symbol: str, fundamental: Dict[str, Any]) -> Dict[str, Any]:
    from services.symbol_validation_service import validate_analysis_symbol

    meta = validate_analysis_symbol(symbol)
    if not meta.get("valid"):
        raise ValueError(meta.get("error") or f"Invalid symbol: {symbol}")

    if not meta.get("is_bank"):
        return fundamental

    from services.bank_financial_metrics import get_bank_financial_metrics

    bank_metrics = get_bank_financial_metrics(symbol)
    if not isinstance(bank_metrics, dict) or not bank_metrics.get("available"):
        raise ValueError(f"Bank metrics unavailable for {symbol}; skip generic fallback scoring")

    fundamental["bank_metrics"] = bank_metrics
    return fundamental


def _component_score(scoring: Dict[str, Any], name: str) -> Optional[float]:
    component = (scoring.get("components") or {}).get(name) or {}
    return _safe_float(component.get("score") if isinstance(component, dict) else None)


def persist_stock_eod(
    symbol: str,
    *,
    market_service=None,
    fundamental_loader: Optional[Callable[[str], Dict[str, Any]]] = None,
    bank_enricher: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    score_func: Optional[Callable[[str, Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Persist latest price, technical snapshot and current scoring snapshot for one stock."""
    symbol = _normalize_symbol(symbol)
    service = market_service or get_market_data_service()

    price_sync = ensure_price_history(
        symbol,
        required_rows=CANONICAL_TECHNICAL_ROWS,
        market_service=service,
    )
    technical_summary = build_db_technical_summary(symbol)

    load_fundamental = fundamental_loader or _load_fundamental
    enrich_bank = bank_enricher or _enrich_bank_metrics
    scorer = score_func or score_stock

    fundamental = load_fundamental(symbol)
    if not isinstance(fundamental, dict):
        raise ValueError(f"Fundamental loader returned invalid data for {symbol}")
    fundamental = enrich_bank(symbol, fundamental)

    scoring = scorer(symbol, technical_summary, fundamental)
    if not isinstance(scoring, dict):
        raise ValueError(f"Scoring engine returned invalid data for {symbol}")

    trade_date = str(technical_summary.get("last_date") or "")[:10]
    if not trade_date:
        raise ValueError(f"Missing technical trade date for {symbol}")

    indicators = technical_summary.get("indicators") or {}
    technical_score = _component_score(scoring, "technical")

    technical_row = upsert_technical_snapshot(
        {
            "symbol": symbol,
            "trade_date": trade_date,
            "rsi": _safe_float(indicators.get("rsi")),
            "macd": _safe_float(indicators.get("macd")),
            "macd_signal": _safe_float(indicators.get("macd_signal")),
            "macd_hist": _safe_float(indicators.get("macd_hist")),
            "ema20": _safe_float(indicators.get("ema20")),
            "ema50": _safe_float(indicators.get("ema50")),
            "ema200": _safe_float(indicators.get("ema200")),
            "bb_upper": _safe_float(indicators.get("bb_upper")),
            "bb_mid": _safe_float(indicators.get("bb_mid")),
            "bb_lower": _safe_float(indicators.get("bb_lower")),
            "technical_score": technical_score,
            "technical_version": TECHNICAL_VERSION,
        }
    )

    profile = str(scoring.get("scoring_profile_version") or "generic-v2")
    scoring_row = upsert_scoring_snapshot(
        {
            "symbol": symbol,
            "trade_date": trade_date,
            "fundamental_score": _component_score(scoring, "fundamental"),
            "valuation_score": _component_score(scoring, "valuation"),
            "technical_score": technical_score,
            "risk_score": _component_score(scoring, "risk"),
            "final_score": _safe_float(scoring.get("final_score")),
            "grade": scoring.get("grade"),
            "eligible": scoring.get("eligible"),
            "scoring_mode": scoring.get("scoring_mode"),
            "scoring_version": scoring.get("version") or "2.0",
            "scoring_profile_version": profile,
            "payload": scoring,
        }
    )

    return {
        "success": True,
        "symbol": symbol,
        "trade_date": trade_date,
        "close": technical_summary.get("last_price"),
        "price_sync": price_sync,
        "technical_score": technical_score,
        "final_score": scoring_row.get("final_score"),
        "grade": scoring_row.get("grade"),
        "scoring_mode": scoring_row.get("scoring_mode"),
        "scoring_profile_version": scoring_row.get("scoring_profile_version"),
        "technical_snapshot": technical_row,
        "scoring_snapshot": scoring_row,
    }


def persist_benchmark_eod(symbol: str, *, market_service=None) -> Dict[str, Any]:
    symbol = _normalize_symbol(symbol)
    sync = ensure_price_history(
        symbol,
        required_rows=BENCHMARK_HISTORY_ROWS,
        market_service=market_service,
    )
    return {
        "success": True,
        "symbol": symbol,
        "trade_date": sync["latest_date"],
        "close": sync["latest_close"],
        "price_sync": sync,
    }


def persist_eod_universe(
    stock_symbols: Sequence[str],
    *,
    benchmarks: Sequence[str] = ("VNINDEX", "VN30"),
    market_service=None,
    fundamental_loader: Optional[Callable[[str], Dict[str, Any]]] = None,
    bank_enricher: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    score_func: Optional[Callable[[str, Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Persist Database v2 EOD state while allowing per-symbol failures."""
    service = market_service or get_market_data_service()

    benchmark_results: List[Dict[str, Any]] = []
    stock_results: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    seen = set()
    normalized_benchmarks = []
    for raw in benchmarks:
        symbol = _normalize_symbol(raw)
        if symbol and symbol not in seen:
            normalized_benchmarks.append(symbol)
            seen.add(symbol)

    normalized_stocks = []
    for raw in stock_symbols:
        symbol = _normalize_symbol(raw)
        if symbol and symbol not in seen:
            normalized_stocks.append(symbol)
            seen.add(symbol)

    for symbol in normalized_benchmarks:
        try:
            benchmark_results.append(
                persist_benchmark_eod(symbol, market_service=service)
            )
        except Exception as exc:
            LOGGER.exception("Database v2 benchmark EOD failed for %s", symbol)
            errors.append(
                {
                    "symbol": symbol,
                    "stage": "benchmark",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    for symbol in normalized_stocks:
        try:
            stock_results.append(
                persist_stock_eod(
                    symbol,
                    market_service=service,
                    fundamental_loader=fundamental_loader,
                    bank_enricher=bank_enricher,
                    score_func=score_func,
                )
            )
        except Exception as exc:
            LOGGER.exception("Database v2 stock EOD failed for %s", symbol)
            errors.append(
                {
                    "symbol": symbol,
                    "stage": "stock",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    return {
        "success": len(errors) == 0,
        "benchmarks": benchmark_results,
        "stocks": stock_results,
        "benchmark_count": len(benchmark_results),
        "stock_count": len(stock_results),
        "errors": errors,
    }
