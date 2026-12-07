from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _price(symbol: str, date: str, close: float):
    import database
    database.upsert_instrument({
        "symbol": symbol,
        "instrument_type": "INDEX" if symbol in {"VNINDEX", "VN30"} else "STOCK",
        "source": "unit-test",
    })
    database.upsert_daily_price({
        "symbol": symbol,
        "trade_date": date,
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 1000,
        "source": "unit-test",
    })


def _tech(symbol: str, date: str, score: float, rsi: float, macd: float, signal: float):
    import database
    database.upsert_technical_snapshot({
        "symbol": symbol,
        "trade_date": date,
        "rsi": rsi,
        "macd": macd,
        "macd_signal": signal,
        "technical_score": score,
        "technical_version": "technical-v1",
    })


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "five_day_v2.db")

        import database
        database.init_db()

        # Stock has 6 dates; benchmarks contain later mismatched rows.
        stock_dates = ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04", "2026-09-07", "2026-09-08"]
        vnindex_dates = ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04", "2026-09-07", "2026-09-08", "2026-09-09"]
        vn30_dates = ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04", "2026-09-07", "2026-09-08", "2026-09-10"]

        for i, d in enumerate(stock_dates):
            _price("FPT", d, 100 + i * 2)
        for i, d in enumerate(vnindex_dates):
            _price("VNINDEX", d, 1000 + i * 5)
        for i, d in enumerate(vn30_dates):
            _price("VN30", d, 1100 + i * 4)

        _tech("FPT", "2026-09-01", 50, 48, 1.0, 0.8)
        _tech("FPT", "2026-09-08", 60, 55, 1.2, 1.0)

        # Valid as-of scoring row.
        database.upsert_scoring_snapshot({
            "symbol": "FPT",
            "trade_date": "2026-09-08",
            "fundamental_score": 60,
            "valuation_score": 70,
            "technical_score": 60,
            "risk_score": 80,
            "final_score": 66.5,
            "grade": "B",
            "eligible": True,
            "scoring_mode": "GENERIC",
            "scoring_version": "2.0",
            "scoring_profile_version": "generic-v2",
        })

        # Future row must NOT leak into an analysis ending 2026-09-08.
        database.upsert_scoring_snapshot({
            "symbol": "FPT",
            "trade_date": "2026-09-09",
            "fundamental_score": 99,
            "valuation_score": 99,
            "technical_score": 99,
            "risk_score": 99,
            "final_score": 99,
            "grade": "A",
            "eligible": True,
            "scoring_mode": "GENERIC",
            "scoring_version": "2.0",
            "scoring_profile_version": "generic-v2",
        })

        from monitoring.five_day_analyzer import analyze_symbol
        from recommendation.engine import recommend

        analysis = analyze_symbol("FPT", sessions=5, analysis_date="2026-09-08")

        assert analysis["success"] is True
        assert analysis["analyzer_version"] == "five-day-v3"
        assert analysis["aligned_dates"] == [
            "2026-09-01",
            "2026-09-02",
            "2026-09-03",
            "2026-09-04",
            "2026-09-07",
            "2026-09-08",
        ]
        assert analysis["end_date"] == "2026-09-08"
        assert analysis["return_interval_count"] == 5
        assert analysis["technical_score_start"] == 50.0
        assert analysis["technical_score_end"] == 60.0
        assert analysis["technical_score_change"] == 10.0
        assert analysis["final_score"] == 66.5
        assert analysis["scoring_trade_date"] == "2026-09-08"
        assert analysis["scoring_as_of_safe"] is True

        rec = recommend(analysis)
        assert rec["system_action"] != "WAIT_FOR_DATA"
        assert rec["quality_band"] != "UNKNOWN"
        assert rec["recommendation_version"] is not None

        unsupported = analyze_symbol("FPT", sessions=5, timeframe="1H")
        assert unsupported["success"] is False
        assert unsupported["requested_timeframe"] == "1H"

        print("PASS | five-day analyzer v3 (legacy command entry)")
        print("aligned_dates =", analysis["aligned_dates"])
        print("return_5d =", analysis["return_5d"])
        print("rs_vnindex =", analysis["relative_strength_vnindex"])
        print("technical_change =", analysis["technical_score_change"])
        print("final_score_as_of =", analysis["final_score"])
        print("recommendation =", rec["system_action"], rec["quality_band"], rec["tactical_state"])


if __name__ == "__main__":
    main()
