"""Five-session analysis using Database v2, aligned by exact trading dates.

Phase 5 v2 principles:
- Read prices from daily_prices.
- Read technical evidence from technical_snapshots.
- Read structural Final Score from scoring_snapshots as-of analysis end date.
- Align stock, VNINDEX and VN30 on the exact same trading dates.
- No network access.
- No look-ahead for scoring snapshots.
- Preserve Recommendation v2 input contract.
- Keep timeframe explicit so multi-timeframe support can be added later.
"""
from __future__ import annotations

from statistics import pstdev
from typing import Any, Dict, List, Optional

from database import (
    get_daily_prices_as_of,
    get_scoring_snapshot_as_of,
    get_snapshots,
    get_technical_snapshots_as_of,
)

ANALYZER_VERSION = "five-day-v2"
DEFAULT_TIMEFRAME = "1D"
SUPPORTED_TIMEFRAMES = {"1D"}
BENCHMARKS = ("VNINDEX", "VN30")
TECHNICAL_VERSION = "technical-v1"


def _num(value: Any) -> Optional[float]:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _return_pct(first: Optional[float], last: Optional[float]) -> Optional[float]:
    if first in (None, 0) or last is None:
        return None
    return (last / first - 1.0) * 100.0


def _daily_returns(closes: List[float]) -> List[float]:
    result: List[float] = []
    for a, b in zip(closes, closes[1:]):
        if a:
            result.append((b / a - 1.0) * 100.0)
    return result


def _max_drawdown_pct(closes: List[float]) -> Optional[float]:
    if not closes:
        return None
    peak = closes[0]
    worst = 0.0
    for value in closes:
        peak = max(peak, value)
        if peak:
            worst = min(worst, (value / peak - 1.0) * 100.0)
    return worst


def _price_map(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        date = str(row.get("trade_date") or "")[:10]
        if date:
            result[date] = row
    return result


def _technical_map(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        date = str(row.get("trade_date") or "")[:10]
        if date:
            result[date] = row
    return result


def _failure(symbol: str, sessions: int, message: str, **extra: Any) -> Dict[str, Any]:
    return {
        "success": False,
        "symbol": symbol,
        "required_sessions": sessions,
        "analyzer_version": ANALYZER_VERSION,
        "timeframe": DEFAULT_TIMEFRAME,
        "error": message,
        **extra,
    }


def analyze_symbol(
    symbol: str,
    sessions: int = 5,
    *,
    analysis_date: Optional[str] = None,
    timeframe: str = DEFAULT_TIMEFRAME,
) -> Dict[str, Any]:
    """Analyze a stock over aligned persisted sessions.

    `sessions=5` preserves the existing Recommendation v2 contract: five aligned
    close observations are used, so the return spans four close-to-close intervals.
    This is exposed in metadata instead of silently redefining the thresholds.
    """
    symbol = str(symbol or "").upper().strip()
    timeframe = str(timeframe or DEFAULT_TIMEFRAME).upper().strip()
    sessions = int(sessions)

    if not symbol:
        return _failure(symbol, sessions, "Symbol is required.")
    if sessions < 2:
        return _failure(symbol, sessions, "sessions must be >= 2.")
    if timeframe not in SUPPORTED_TIMEFRAMES:
        return _failure(
            symbol,
            sessions,
            f"Timeframe {timeframe} is not supported yet.",
            requested_timeframe=timeframe,
            supported_timeframes=sorted(SUPPORTED_TIMEFRAMES),
        )

    # Fetch a wider persisted window because benchmark calendars may contain
    # different/missing rows. No network calls occur here.
    fetch_limit = max(60, sessions * 4)
    stock_rows = get_daily_prices_as_of(symbol, end_date=analysis_date, limit=fetch_limit)
    vnindex_rows = get_daily_prices_as_of("VNINDEX", end_date=analysis_date, limit=fetch_limit)
    vn30_rows = get_daily_prices_as_of("VN30", end_date=analysis_date, limit=fetch_limit)

    if not stock_rows:
        stock_rows = get_snapshots(symbol, limit=fetch_limit)
    if not vnindex_rows:
        vnindex_rows = get_snapshots("VNINDEX", limit=fetch_limit)
    if not vn30_rows:
        vn30_rows = get_snapshots("VN30", limit=fetch_limit)

    stock_map = _price_map(stock_rows)
    vnindex_map = _price_map(vnindex_rows)
    vn30_map = _price_map(vn30_rows)

    common_dates = sorted(set(stock_map) & set(vnindex_map) & set(vn30_map))
    if len(common_dates) < sessions:
        return _failure(
            symbol,
            sessions,
            f"Chưa đủ {sessions} phiên chung giữa {symbol}, VNINDEX và VN30.",
            available_common_sessions=len(common_dates),
            stock_sessions=len(stock_map),
            vnindex_sessions=len(vnindex_map),
            vn30_sessions=len(vn30_map),
        )

    aligned_dates = common_dates[-sessions:]
    start_date = aligned_dates[0]
    end_date = aligned_dates[-1]

    stock_closes = [_num(stock_map[d].get("close")) for d in aligned_dates]
    vnindex_closes = [_num(vnindex_map[d].get("close")) for d in aligned_dates]
    vn30_closes = [_num(vn30_map[d].get("close")) for d in aligned_dates]

    if any(value is None for value in stock_closes):
        return _failure(symbol, sessions, "Thiếu giá đóng cửa của cổ phiếu trong cửa sổ đã align.")
    if any(value is None for value in vnindex_closes):
        return _failure(symbol, sessions, "Thiếu giá đóng cửa VNINDEX trong cửa sổ đã align.")
    if any(value is None for value in vn30_closes):
        return _failure(symbol, sessions, "Thiếu giá đóng cửa VN30 trong cửa sổ đã align.")

    stock_values = [float(x) for x in stock_closes if x is not None]
    vnindex_values = [float(x) for x in vnindex_closes if x is not None]
    vn30_values = [float(x) for x in vn30_closes if x is not None]

    stock_return = _return_pct(stock_values[0], stock_values[-1])
    vnindex_return = _return_pct(vnindex_values[0], vnindex_values[-1])
    vn30_return = _return_pct(vn30_values[0], vn30_values[-1])

    daily = _daily_returns(stock_values)
    volatility = pstdev(daily) if len(daily) >= 2 else 0.0

    technical_rows = get_technical_snapshots_as_of(
        symbol,
        end_date=end_date,
        limit=max(60, sessions * 4),
        technical_version=TECHNICAL_VERSION,
    )
    tech_map = _technical_map(technical_rows)
    tech_start = tech_map.get(start_date) or stock_map.get(start_date) or {}
    tech_end = tech_map.get(end_date) or stock_map.get(end_date) or {}

    technical_start = _num(tech_start.get("technical_score"))
    technical_end = _num(tech_end.get("technical_score"))
    technical_change = (
        technical_end - technical_start
        if technical_start is not None and technical_end is not None
        else None
    )

    scoring = get_scoring_snapshot_as_of(symbol, end_date=end_date) or stock_map.get(end_date) or {}

    final_score = _num(scoring.get("final_score"))
    average_close = sum(stock_values) / len(stock_values)

    return {
        "success": True,
        "symbol": symbol,
        "analyzer_version": ANALYZER_VERSION,
        "timeframe": timeframe,
        "window_sessions": sessions,
        "window_price_points": sessions,
        "return_interval_count": sessions - 1,
        "return_definition": "first_to_last_close_of_aligned_session_window",
        "start_date": start_date,
        "end_date": end_date,
        "analysis_date": end_date,
        "aligned_dates": aligned_dates,
        "alignment_mode": "exact_common_trading_dates",
        "start_close": round(stock_values[0], 4),
        "end_close": round(stock_values[-1], 4),
        "average_close_5d": round(average_close, 4),
        "avg_close_5d": round(average_close, 4),
        "return_5d": round(stock_return, 4) if stock_return is not None else None,
        "volatility_5d": round(volatility, 4),
        "max_drawdown_5d": round(_max_drawdown_pct(stock_values) or 0.0, 4),
        "vnindex_return_5d": round(vnindex_return, 4) if vnindex_return is not None else None,
        "vn30_return_5d": round(vn30_return, 4) if vn30_return is not None else None,
        "relative_strength_vnindex": (
            round(stock_return - vnindex_return, 4)
            if stock_return is not None and vnindex_return is not None
            else None
        ),
        "relative_strength_vn30": (
            round(stock_return - vn30_return, 4)
            if stock_return is not None and vn30_return is not None
            else None
        ),
        "technical_score_start": technical_start,
        "technical_score_end": technical_end,
        "technical_score_change": technical_change,
        "rsi_start": _num(tech_start.get("rsi")),
        "rsi_end": _num(tech_end.get("rsi")),
        "macd_end": _num(tech_end.get("macd")),
        "macd_signal_end": _num(tech_end.get("macd_signal")),
        "technical_version": TECHNICAL_VERSION,
        "technical_start_available": bool(tech_start),
        "technical_end_available": bool(tech_end),
        "final_score": final_score,
        "grade": scoring.get("grade"),
        "scoring_mode": scoring.get("scoring_mode"),
        "scoring_profile_version": scoring.get("scoring_profile_version"),
        "scoring_trade_date": scoring.get("trade_date"),
        "scoring_as_of_safe": (
            not scoring.get("trade_date")
            or str(scoring.get("trade_date"))[:10] <= end_date
        ),
    }
