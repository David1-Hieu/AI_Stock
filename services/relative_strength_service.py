"""Relative Strength service for Phase 5.5.1.

Design:
- Database v2 daily_prices only; no network calls.
- Exact common-trading-date alignment between stock and benchmark.
- True trading-interval horizons:
    1D = 1 interval -> 2 aligned closes
    1W = 5 intervals -> 6 aligned closes
    1M = 20 intervals -> 21 aligned closes
- Supports as-of dates for anti-lookahead research/backtesting.
- RS = stock return (%) - benchmark return (%).
- RS is informational/filter evidence only; this module does not modify Final Score.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from database import get_daily_prices_as_of

RS_VERSION = "relative-strength-v1"
DEFAULT_BENCHMARK = "VNINDEX"
SUPPORTED_BENCHMARKS = {"VNINDEX", "VN30"}
HORIZON_INTERVALS = {
    "1D": 1,
    "1W": 5,
    "1M": 20,
}
DEFAULT_LOAD_LIMIT = 90

PriceLoader = Callable[..., List[Dict[str, Any]]]


def _normalize_symbol(value: Any) -> str:
    return str(value or "").upper().strip()


def _validate_stock_symbol(value: Any) -> str:
    symbol = _normalize_symbol(value)
    if not re.fullmatch(r"[A-Z]{3}", symbol):
        raise ValueError("Stock symbol must contain exactly 3 letters")
    return symbol


def _validate_benchmark(value: Any) -> str:
    benchmark = _normalize_symbol(value or DEFAULT_BENCHMARK)
    if benchmark not in SUPPORTED_BENCHMARKS:
        raise ValueError(
            f"Unsupported benchmark: {benchmark}. "
            f"Supported: {', '.join(sorted(SUPPORTED_BENCHMARKS))}"
        )
    return benchmark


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


def _normalize_date(value: Any) -> str:
    text = str(value or "").strip()
    return text[:10] if len(text) >= 10 else ""


def _price_map(rows: Iterable[Mapping[str, Any]]) -> Dict[str, float]:
    result: Dict[str, float] = {}
    for row in rows or []:
        if not isinstance(row, Mapping):
            continue
        trade_date = _normalize_date(row.get("trade_date") or row.get("date"))
        close = _safe_float(row.get("close"))
        if trade_date and close is not None and close > 0:
            result[trade_date] = close
    return result


def _align_price_rows(
    stock_rows: Iterable[Mapping[str, Any]],
    benchmark_rows: Iterable[Mapping[str, Any]],
    *,
    as_of_date: Optional[str] = None,
) -> List[Dict[str, float]]:
    stock = _price_map(stock_rows)
    benchmark = _price_map(benchmark_rows)

    dates = sorted(set(stock).intersection(benchmark))
    if as_of_date:
        cutoff = _normalize_date(as_of_date)
        dates = [date for date in dates if date <= cutoff]

    return [
        {
            "trade_date": date,
            "stock_close": stock[date],
            "benchmark_close": benchmark[date],
        }
        for date in dates
    ]


def _pct_return(start: float, end: float) -> Optional[float]:
    if start is None or end is None or start == 0:
        return None
    return (end / start - 1.0) * 100.0


def _round(value: Optional[float], digits: int = 4) -> Optional[float]:
    return round(value, digits) if value is not None else None


def _horizon_result(
    aligned: Sequence[Mapping[str, Any]],
    *,
    label: str,
    intervals: int,
) -> Dict[str, Any]:
    required_points = int(intervals) + 1

    if len(aligned) < required_points:
        return {
            "label": label,
            "intervals": int(intervals),
            "required_points": required_points,
            "available": False,
            "start_date": None,
            "end_date": aligned[-1]["trade_date"] if aligned else None,
            "stock_start_close": None,
            "stock_end_close": None,
            "benchmark_start_close": None,
            "benchmark_end_close": None,
            "stock_return": None,
            "benchmark_return": None,
            "relative_strength": None,
            "reason": (
                f"Need {required_points} aligned closes for {intervals} "
                f"trading intervals; found {len(aligned)}"
            ),
        }

    window = aligned[-required_points:]
    start = window[0]
    end = window[-1]

    stock_return = _pct_return(
        float(start["stock_close"]),
        float(end["stock_close"]),
    )
    benchmark_return = _pct_return(
        float(start["benchmark_close"]),
        float(end["benchmark_close"]),
    )
    relative_strength = (
        stock_return - benchmark_return
        if stock_return is not None and benchmark_return is not None
        else None
    )

    return {
        "label": label,
        "intervals": int(intervals),
        "required_points": required_points,
        "available": relative_strength is not None,
        "start_date": start["trade_date"],
        "end_date": end["trade_date"],
        "stock_start_close": _round(float(start["stock_close"])),
        "stock_end_close": _round(float(end["stock_close"])),
        "benchmark_start_close": _round(float(start["benchmark_close"])),
        "benchmark_end_close": _round(float(end["benchmark_close"])),
        "stock_return": _round(stock_return),
        "benchmark_return": _round(benchmark_return),
        "relative_strength": _round(relative_strength),
        "reason": None,
    }


def _load_prices(
    loader: PriceLoader,
    symbol: str,
    *,
    end_date: Optional[str],
    limit: int,
) -> List[Dict[str, Any]]:
    return loader(
        symbol,
        end_date=end_date,
        limit=int(limit),
    )


def _build_payload(
    symbol: str,
    benchmark: str,
    stock_rows: Sequence[Mapping[str, Any]],
    benchmark_rows: Sequence[Mapping[str, Any]],
    *,
    as_of_date: Optional[str],
) -> Dict[str, Any]:
    aligned = _align_price_rows(
        stock_rows,
        benchmark_rows,
        as_of_date=as_of_date,
    )

    horizons = {
        label: _horizon_result(
            aligned,
            label=label,
            intervals=intervals,
        )
        for label, intervals in HORIZON_INTERVALS.items()
    }

    available = [
        label for label, result in horizons.items()
        if result.get("available")
    ]
    missing = [
        label for label, result in horizons.items()
        if not result.get("available")
    ]

    def value(label: str, field: str) -> Optional[float]:
        return horizons[label].get(field)

    return {
        "success": bool(available),
        "version": RS_VERSION,
        "symbol": symbol,
        "benchmark": benchmark,
        "as_of_requested": _normalize_date(as_of_date) if as_of_date else None,
        "as_of_date": aligned[-1]["trade_date"] if aligned else None,
        "alignment_mode": "exact_common_trading_dates",
        "horizon_definition": "trading_intervals",
        "aligned_points_loaded": len(aligned),
        "available_horizons": available,
        "missing_horizons": missing,

        "rs_1d": value("1D", "relative_strength"),
        "rs_1w": value("1W", "relative_strength"),
        "rs_1m": value("1M", "relative_strength"),

        "stock_return_1d": value("1D", "stock_return"),
        "stock_return_1w": value("1W", "stock_return"),
        "stock_return_1m": value("1M", "stock_return"),

        "benchmark_return_1d": value("1D", "benchmark_return"),
        "benchmark_return_1w": value("1W", "benchmark_return"),
        "benchmark_return_1m": value("1M", "benchmark_return"),

        "horizons": horizons,
        "error": None if available else "Insufficient aligned price history",
    }


def calculate_relative_strength(
    symbol: str,
    *,
    benchmark: str = DEFAULT_BENCHMARK,
    as_of_date: Optional[str] = None,
    load_limit: int = DEFAULT_LOAD_LIMIT,
    price_loader: PriceLoader = get_daily_prices_as_of,
) -> Dict[str, Any]:
    """Calculate 1D/1W/1M RS for one stock from Database v2."""
    stock = _validate_stock_symbol(symbol)
    bench = _validate_benchmark(benchmark)
    limit = max(int(load_limit), max(HORIZON_INTERVALS.values()) + 1)

    stock_rows = _load_prices(
        price_loader,
        stock,
        end_date=as_of_date,
        limit=limit,
    )
    benchmark_rows = _load_prices(
        price_loader,
        bench,
        end_date=as_of_date,
        limit=limit,
    )

    return _build_payload(
        stock,
        bench,
        stock_rows,
        benchmark_rows,
        as_of_date=as_of_date,
    )


def calculate_relative_strength_many(
    symbols: Sequence[str],
    *,
    benchmark: str = DEFAULT_BENCHMARK,
    as_of_date: Optional[str] = None,
    load_limit: int = DEFAULT_LOAD_LIMIT,
    price_loader: PriceLoader = get_daily_prices_as_of,
) -> Dict[str, Any]:
    """Calculate RS for many stocks while loading benchmark prices only once."""
    bench = _validate_benchmark(benchmark)
    limit = max(int(load_limit), max(HORIZON_INTERVALS.values()) + 1)

    normalized: List[str] = []
    seen = set()
    for raw in symbols:
        stock = _validate_stock_symbol(raw)
        if stock not in seen:
            normalized.append(stock)
            seen.add(stock)

    benchmark_rows = _load_prices(
        price_loader,
        bench,
        end_date=as_of_date,
        limit=limit,
    )

    rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for stock in normalized:
        try:
            stock_rows = _load_prices(
                price_loader,
                stock,
                end_date=as_of_date,
                limit=limit,
            )
            rows.append(
                _build_payload(
                    stock,
                    bench,
                    stock_rows,
                    benchmark_rows,
                    as_of_date=as_of_date,
                )
            )
        except Exception as exc:
            errors.append({
                "symbol": stock,
                "error": f"{type(exc).__name__}: {exc}",
            })

    return {
        "success": len(errors) == 0 and bool(rows),
        "version": RS_VERSION,
        "benchmark": bench,
        "as_of_requested": _normalize_date(as_of_date) if as_of_date else None,
        "count": len(rows),
        "data": rows,
        "errors": errors,
    }


def _parse_symbols(raw: str) -> List[str]:
    values = re.split(r"[\s,;]+", str(raw or "").strip())
    return [value for value in values if value]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Calculate DB-v2 Relative Strength versus VNINDEX/VN30."
    )
    parser.add_argument("symbols", help="Ticker(s), comma/space separated")
    parser.add_argument(
        "--benchmark",
        default=DEFAULT_BENCHMARK,
        choices=sorted(SUPPORTED_BENCHMARKS),
    )
    parser.add_argument("--as-of", dest="as_of_date", default=None)
    args = parser.parse_args()

    symbols = _parse_symbols(args.symbols)
    result = calculate_relative_strength_many(
        symbols,
        benchmark=args.benchmark,
        as_of_date=args.as_of_date,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
