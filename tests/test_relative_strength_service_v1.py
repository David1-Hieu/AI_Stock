from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _date(day: int) -> str:
    return f"2026-08-{day:02d}"


def _seed(database, symbol: str, days, close_func):
    for day in days:
        close = float(close_func(day))
        database.upsert_daily_price({
            "symbol": symbol,
            "trade_date": _date(day),
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 1_000_000,
            "source": "unit-test",
        })


def _assert_close(actual, expected, tolerance=1e-4):
    assert actual is not None
    assert abs(float(actual) - float(expected)) <= tolerance, (actual, expected)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "rs_v1.db")

        import database
        from services.relative_strength_service import (
            calculate_relative_strength,
            calculate_relative_strength_many,
        )

        database.init_db()

        # Deliberately misalign two dates. Exact intersection is:
        # 1..25 excluding 10 and 11 => 23 common points.
        stock_days = [d for d in range(1, 27) if d != 10]
        benchmark_days = [d for d in range(1, 27) if d != 11]

        _seed(database, "FPT", stock_days, lambda d: 100 + d)
        _seed(database, "VNINDEX", benchmark_days, lambda d: 200 + d)

        # Add a huge future move on day 26. as_of=25 must exclude it.
        # (Already seeded by the formulas above; overwrite with extreme values.)
        database.upsert_daily_price({
            "symbol": "FPT",
            "trade_date": _date(26),
            "open": 1000.0, "high": 1000.0, "low": 1000.0,
            "close": 1000.0, "volume": 1_000_000, "source": "future-test",
        })
        database.upsert_daily_price({
            "symbol": "VNINDEX",
            "trade_date": _date(26),
            "open": 100.0, "high": 100.0, "low": 100.0,
            "close": 100.0, "volume": 1_000_000, "source": "future-test",
        })

        result = calculate_relative_strength(
            "FPT",
            benchmark="VNINDEX",
            as_of_date="2026-08-25",
        )

        assert result["success"] is True
        assert result["as_of_date"] == "2026-08-25"
        assert result["alignment_mode"] == "exact_common_trading_dates"
        assert result["horizon_definition"] == "trading_intervals"
        assert result["aligned_points_loaded"] == 23
        assert result["available_horizons"] == ["1D", "1W", "1M"]

        # 1D: day 24 -> 25
        stock_1d = (125 / 124 - 1) * 100
        index_1d = (225 / 224 - 1) * 100
        _assert_close(result["stock_return_1d"], stock_1d)
        _assert_close(result["benchmark_return_1d"], index_1d)
        _assert_close(result["rs_1d"], stock_1d - index_1d)

        # 1W = 5 trading intervals = 6 aligned closes: day 20 -> 25
        stock_1w = (125 / 120 - 1) * 100
        index_1w = (225 / 220 - 1) * 100
        _assert_close(result["rs_1w"], stock_1w - index_1w)
        assert result["horizons"]["1W"]["intervals"] == 5
        assert result["horizons"]["1W"]["required_points"] == 6
        assert result["horizons"]["1W"]["start_date"] == "2026-08-20"

        # 1M = 20 trading intervals = 21 aligned closes.
        # 23 common points => the 21-point window begins on day 3.
        stock_1m = (125 / 103 - 1) * 100
        index_1m = (225 / 203 - 1) * 100
        _assert_close(result["rs_1m"], stock_1m - index_1m)
        assert result["horizons"]["1M"]["start_date"] == "2026-08-03"
        assert result["horizons"]["1M"]["end_date"] == "2026-08-25"

        # Anti-lookahead: without as_of, extreme day 26 becomes the end date.
        future = calculate_relative_strength("FPT", benchmark="VNINDEX")
        assert future["as_of_date"] == "2026-08-26"
        assert future["rs_1d"] != result["rs_1d"]

        # Sparse symbol: enough for 1D/1W but not 1M.
        _seed(database, "VIC", range(20, 26), lambda d: 300 + d)
        sparse = calculate_relative_strength(
            "VIC",
            benchmark="VNINDEX",
            as_of_date="2026-08-25",
        )
        assert sparse["success"] is True
        assert sparse["rs_1d"] is not None
        assert sparse["rs_1w"] is not None
        assert sparse["rs_1m"] is None
        assert sparse["missing_horizons"] == ["1M"]

        many = calculate_relative_strength_many(
            ["fpt", "vic", "FPT"],
            benchmark="VNINDEX",
            as_of_date="2026-08-25",
        )
        assert many["success"] is True
        assert many["count"] == 2
        assert [row["symbol"] for row in many["data"]] == ["FPT", "VIC"]

        print("PASS | relative strength service v1")
        print(
            "FPT",
            "RS1D=", result["rs_1d"],
            "RS1W=", result["rs_1w"],
            "RS1M=", result["rs_1m"],
        )
        print(
            "alignment =",
            result["aligned_points_loaded"],
            "points | as_of =",
            result["as_of_date"],
        )
        print("anti_lookahead = PASS")
        print("partial_horizon = PASS")


if __name__ == "__main__":
    main()
