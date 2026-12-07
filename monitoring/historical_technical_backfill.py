"""Backfill point-in-time technical snapshots from Database v2 daily_prices.

Design rules:
- No network calls.
- Reads canonical EOD OHLCV from database.daily_prices.
- Reuses technical.compute_indicators() and technical.detect_signals().
- Reuses screening.scoring_engine.score_technical().
- Computes indicators once over chronological price history; all indicators are causal.
- For each saved date, signal detection sees only rows up to that date.
- Writes only database.technical_snapshots.
"""
from __future__ import annotations

import argparse
import logging
import math
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from database import get_daily_prices, upsert_technical_snapshot
from screening.scoring_engine import score_technical
import technical

LOGGER = logging.getLogger(__name__)

DEFAULT_SYMBOLS = ["VCB", "ACB", "MBB", "FPT", "HPG", "VNM"]
DEFAULT_TECHNICAL_VERSION = "technical-v1"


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


def _price_rows_to_dataframe(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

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
    return df


def _trend_from_row(row: pd.Series) -> str:
    ema50 = _safe_float(row.get("ema50"))
    ema200 = _safe_float(row.get("ema200"))
    if ema50 is None or ema200 is None:
        return "SIDEWAY"
    if ema50 > ema200:
        return "TĂNG"
    if ema50 < ema200:
        return "GIẢM"
    return "SIDEWAY"


def _summary_for_prefix(prefix: pd.DataFrame) -> Dict[str, Any]:
    latest = prefix.iloc[-1]
    signals = technical.detect_signals(prefix)
    return {
        "last_price": _safe_float(latest.get("close")),
        "last_date": pd.to_datetime(latest.get("date")).strftime("%Y-%m-%d"),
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
        "trend": _trend_from_row(latest),
    }


def build_symbol_snapshots(
    symbol: str,
    *,
    price_history: int = 600,
    snapshot_limit: int = 260,
    technical_version: str = DEFAULT_TECHNICAL_VERSION,
) -> Dict[str, Any]:
    """Build and persist historical technical snapshots for one symbol."""
    symbol = _normalize_symbol(symbol)
    if not symbol:
        raise ValueError("symbol must not be empty")

    price_history = max(int(price_history), 220)
    snapshot_limit = max(int(snapshot_limit), 1)

    price_rows = get_daily_prices(symbol, price_history)
    if len(price_rows) < 220:
        raise ValueError(
            f"{symbol} has only {len(price_rows)} daily_prices rows; need at least 220 "
            "for stable EMA200-based technical analysis"
        )

    raw_df = _price_rows_to_dataframe(price_rows)
    indicator_df = technical.compute_indicators(raw_df)

    # Save only the requested most recent valid indicator rows.
    start_index = max(0, len(indicator_df) - snapshot_limit)
    saved = 0
    first_date = None
    last_date = None

    for idx in range(start_index, len(indicator_df)):
        # Point-in-time rule: signal logic sees no rows after this date.
        prefix = indicator_df.iloc[: idx + 1].copy()
        latest = prefix.iloc[-1]
        summary = _summary_for_prefix(prefix)
        technical_result = score_technical(summary)

        trade_date = pd.to_datetime(latest.get("date")).strftime("%Y-%m-%d")
        snapshot = {
            "symbol": symbol,
            "trade_date": trade_date,
            "rsi": _safe_float(latest.get("rsi")),
            "macd": _safe_float(latest.get("macd")),
            "macd_signal": _safe_float(latest.get("macd_signal")),
            "macd_hist": _safe_float(latest.get("macd_hist")),
            "ema20": _safe_float(latest.get("ema20")),
            "ema50": _safe_float(latest.get("ema50")),
            "ema200": _safe_float(latest.get("ema200")),
            "bb_upper": _safe_float(latest.get("bb_upper")),
            "bb_mid": _safe_float(latest.get("bb_mid")),
            "bb_lower": _safe_float(latest.get("bb_lower")),
            "technical_score": _safe_float(technical_result.get("score")),
            "technical_version": technical_version,
        }
        upsert_technical_snapshot(snapshot)
        saved += 1
        first_date = first_date or trade_date
        last_date = trade_date

    return {
        "symbol": symbol,
        "price_rows": len(price_rows),
        "valid_indicator_rows": len(indicator_df),
        "rows_saved": saved,
        "first_date": first_date,
        "last_date": last_date,
        "technical_version": technical_version,
    }


def build_many(
    symbols: Sequence[str],
    *,
    price_history: int = 600,
    snapshot_limit: int = 260,
    technical_version: str = DEFAULT_TECHNICAL_VERSION,
) -> Dict[str, Any]:
    normalized: List[str] = []
    seen = set()
    for item in symbols:
        symbol = _normalize_symbol(item)
        if symbol and symbol not in seen:
            normalized.append(symbol)
            seen.add(symbol)

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for index, symbol in enumerate(normalized, start=1):
        LOGGER.info("[%s/%s] Historical technical %s", index, len(normalized), symbol)
        try:
            result = build_symbol_snapshots(
                symbol,
                price_history=price_history,
                snapshot_limit=snapshot_limit,
                technical_version=technical_version,
            )
            results.append(result)
            LOGGER.info(
                "%s saved=%s valid=%s price_rows=%s %s -> %s",
                symbol,
                result["rows_saved"],
                result["valid_indicator_rows"],
                result["price_rows"],
                result["first_date"],
                result["last_date"],
            )
        except Exception as exc:
            LOGGER.exception("Historical technical failed for %s", symbol)
            errors.append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})

    return {
        "success": len(errors) == 0,
        "requested_symbols": normalized,
        "completed": len(results),
        "failed": len(errors),
        "price_history": int(price_history),
        "snapshot_limit": int(snapshot_limit),
        "technical_version": technical_version,
        "results": results,
        "errors": errors,
    }


def _parse_symbols(raw: Optional[str]) -> List[str]:
    if not raw:
        return list(DEFAULT_SYMBOLS)
    return [_normalize_symbol(x) for x in raw.replace(";", ",").split(",") if _normalize_symbol(x)]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill point-in-time technical snapshots from Database v2 daily_prices."
    )
    parser.add_argument(
        "--symbols",
        default=None,
        help="Comma-separated stock symbols. Default: VCB,ACB,MBB,FPT,HPG,VNM",
    )
    parser.add_argument(
        "--price-history",
        type=int,
        default=600,
        help="Maximum daily_prices rows loaded per symbol. Default: 600",
    )
    parser.add_argument(
        "--snapshot-limit",
        type=int,
        default=260,
        help="Maximum most-recent valid technical snapshots to save. Default: 260",
    )
    parser.add_argument(
        "--technical-version",
        default=DEFAULT_TECHNICAL_VERSION,
        help=f"Version key persisted in DB. Default: {DEFAULT_TECHNICAL_VERSION}",
    )
    parser.add_argument("--verbose", action="store_true")
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    result = build_many(
        _parse_symbols(args.symbols),
        price_history=args.price_history,
        snapshot_limit=args.snapshot_limit,
        technical_version=args.technical_version,
    )

    print()
    print("HISTORICAL TECHNICAL BACKFILL V1")
    print("=" * 80)
    for row in result["results"]:
        print(
            f"{row['symbol']:<8} price={row['price_rows']:<4} "
            f"valid={row['valid_indicator_rows']:<4} saved={row['rows_saved']:<4} "
            f"{row['first_date']} -> {row['last_date']} "
            f"| {row['technical_version']}"
        )

    if result["errors"]:
        print("\nERRORS")
        for item in result["errors"]:
            print(f"{item['symbol']}: {item['error']}")

    print(
        f"\nCompleted={result['completed']} Failed={result['failed']} "
        f"Requested={len(result['requested_symbols'])}"
    )
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
