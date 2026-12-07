"""Historical EOD price backfill into Database v2.

This module is intentionally limited to canonical OHLCV history:
- reads through services.market_data_service.MarketDataService
- persists only into database.daily_prices + instruments
- does NOT fabricate historical fundamental/scoring values
- does NOT touch legacy daily_snapshots
"""
from __future__ import annotations

import argparse
import logging
import math
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence

from database import upsert_daily_price, upsert_instrument
from services.market_data_service import INDEX_SYMBOLS, get_market_data_service

LOGGER = logging.getLogger(__name__)

DEFAULT_SYMBOLS = ["VCB", "ACB", "MBB", "FPT", "HPG", "VNM", "VNINDEX", "VN30"]


def _normalize_symbol(symbol: Any) -> str:
    return str(symbol or "").strip().upper()


def _safe_number(value: Any) -> Optional[float]:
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
        # pandas Timestamp / datetime / date all stringify safely to YYYY-MM-DD...
        text = str(value)
        return text[:10] if len(text) >= 10 else None
    except Exception:
        return None


def _source_label(df) -> str:
    provider = str(df.attrs.get("provider") or "")
    detail = str(df.attrs.get("provider_detail") or "")
    route = str(df.attrs.get("route") or "")
    parts = [x for x in [route, provider, detail] if x]
    return " | ".join(parts)


def dataframe_to_price_rows(symbol: str, df) -> List[Dict[str, Any]]:
    """Normalize a MarketDataService dataframe into canonical DB rows."""
    symbol = _normalize_symbol(symbol)
    if df is None or df.empty:
        return []

    source = _source_label(df)
    rows: List[Dict[str, Any]] = []

    for item in df.to_dict(orient="records"):
        trade_date = _trade_date(item.get("date"))
        close = _safe_number(item.get("close"))

        # close + date are the minimum requirements for a usable EOD row.
        if not trade_date or close is None:
            continue

        rows.append(
            {
                "symbol": symbol,
                "trade_date": trade_date,
                "open": _safe_number(item.get("open")),
                "high": _safe_number(item.get("high")),
                "low": _safe_number(item.get("low")),
                "close": close,
                "volume": _safe_number(item.get("volume")),
                "source": source,
            }
        )

    # Defensively deduplicate by trade_date, preserving the last normalized row.
    dedup: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        dedup[row["trade_date"]] = row
    return [dedup[key] for key in sorted(dedup)]


def backfill_symbol(
    symbol: str,
    *,
    days: int = 260,
    market_service=None,
) -> Dict[str, Any]:
    """Fetch and upsert one symbol. Safe to run repeatedly."""
    symbol = _normalize_symbol(symbol)
    if not symbol:
        raise ValueError("symbol must not be empty")

    service = market_service or get_market_data_service()
    requested_days = max(int(days), 1)

    df = service.get_ohlcv(symbol, days=requested_days, interval="1D")
    rows = dataframe_to_price_rows(symbol, df)
    if not rows:
        raise ValueError(f"No valid EOD rows returned for {symbol}")

    is_index = symbol in INDEX_SYMBOLS
    upsert_instrument(
        {
            "symbol": symbol,
            "instrument_type": "INDEX" if is_index else "STOCK",
            "source": _source_label(df),
        }
    )

    for row in rows:
        upsert_daily_price(row)

    return {
        "symbol": symbol,
        "requested_days": requested_days,
        "rows_saved": len(rows),
        "first_date": rows[0]["trade_date"],
        "last_date": rows[-1]["trade_date"],
        "source": rows[-1].get("source") or "",
        "is_index": is_index,
    }


def backfill_many(
    symbols: Sequence[str],
    *,
    days: int = 260,
    delay_seconds: float = 1.0,
    market_service=None,
) -> Dict[str, Any]:
    """Backfill many symbols while allowing per-symbol failure."""
    normalized: List[str] = []
    seen = set()

    for symbol in symbols:
        code = _normalize_symbol(symbol)
        if code and code not in seen:
            normalized.append(code)
            seen.add(code)

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for index, symbol in enumerate(normalized, start=1):
        LOGGER.info("[%s/%s] Backfill %s", index, len(normalized), symbol)
        try:
            result = backfill_symbol(
                symbol,
                days=days,
                market_service=market_service,
            )
            results.append(result)
            LOGGER.info(
                "Saved %s rows for %s (%s -> %s) source=%s",
                result["rows_saved"],
                symbol,
                result["first_date"],
                result["last_date"],
                result["source"],
            )
        except Exception as exc:
            LOGGER.exception("Backfill failed for %s", symbol)
            errors.append(
                {
                    "symbol": symbol,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

        if index < len(normalized) and delay_seconds > 0:
            time.sleep(float(delay_seconds))

    return {
        "success": len(errors) == 0,
        "requested_symbols": normalized,
        "days": int(days),
        "completed": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    }


def _parse_symbols(raw: Optional[str]) -> List[str]:
    if not raw:
        return list(DEFAULT_SYMBOLS)
    values = []
    for part in raw.replace(";", ",").split(","):
        code = _normalize_symbol(part)
        if code:
            values.append(code)
    return values


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill historical daily OHLCV into Database v2 daily_prices."
    )
    parser.add_argument(
        "--symbols",
        default=None,
        help="Comma-separated symbols. Default: VCB,ACB,MBB,FPT,HPG,VNM,VNINDEX,VN30",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=260,
        help="Requested trading rows per symbol. Default: 260",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay between symbols in seconds. Default: 1.0",
    )
    parser.add_argument("--verbose", action="store_true")
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    result = backfill_many(
        _parse_symbols(args.symbols),
        days=args.days,
        delay_seconds=args.delay,
    )

    print()
    print("HISTORICAL PRICE BACKFILL V1")
    print("=" * 72)
    for row in result["results"]:
        print(
            f"{row['symbol']:<10} rows={row['rows_saved']:<4} "
            f"{row['first_date']} -> {row['last_date']} "
            f"| {row['source']}"
        )

    if result["errors"]:
        print("\nERRORS")
        for item in result["errors"]:
            print(f"{item['symbol']}: {item['error']}")

    print(
        f"\nCompleted={result['completed']} "
        f"Failed={result['failed']} "
        f"Requested={len(result['requested_symbols'])}"
    )
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
