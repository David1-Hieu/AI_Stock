from __future__ import annotations

import inspect
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "cleanup_v2.db")

        import database
        database.init_db()

        database.upsert_instrument(
            {"symbol": "FPT", "instrument_type": "STOCK", "source": "unit-test"}
        )
        dates = [
            "2026-09-01",
            "2026-09-02",
            "2026-09-03",
            "2026-09-04",
            "2026-09-08",
        ]
        for idx, date in enumerate(dates):
            database.upsert_daily_price(
                {
                    "symbol": "FPT",
                    "trade_date": date,
                    "open": 100 + idx,
                    "high": 101 + idx,
                    "low": 99 + idx,
                    "close": 100 + idx,
                    "volume": 1000 + idx,
                    "source": "unit-test",
                }
            )
            database.upsert_technical_snapshot(
                {
                    "symbol": "FPT",
                    "trade_date": date,
                    "rsi": 50 + idx,
                    "macd": 1 + idx * 0.1,
                    "macd_signal": 0.9 + idx * 0.1,
                    "technical_score": 50 + idx,
                    "technical_version": "technical-v1",
                }
            )

        database.upsert_scoring_snapshot(
            {
                "symbol": "FPT",
                "trade_date": "2026-09-08",
                "fundamental_score": 60,
                "valuation_score": 70,
                "technical_score": 54,
                "risk_score": 80,
                "final_score": 66,
                "grade": "B",
                "eligible": True,
                "scoring_mode": "GENERIC",
                "scoring_version": "2.0",
                "scoring_profile_version": "generic-v2",
            }
        )

        history = database.get_monitor_history_v2("FPT", 5)
        assert len(history) == 5
        assert history[-1]["close"] == 104
        assert history[-1]["rsi"] == 54
        assert history[-1]["final_score"] == 66

        latest = database.get_latest_market_snapshot_v2("FPT")
        assert latest is not None
        assert latest["trade_date"] == "2026-09-08"
        assert latest["technical_score"] == 54

        database.upsert_holding("FPT", 10, 90)
        holding = database.get_holdings()[0]
        assert holding["current_price"] == 104
        assert holding["price_date"] == "2026-09-08"

        before_legacy = database.get_database_v2_status()["tables"]["daily_snapshots"]
        database.upsert_analysis_snapshot_v2(
            {
                "symbol": "HPG",
                "trade_date": "2026-09-08",
                "open": 20,
                "high": 22,
                "low": 19,
                "close": 21,
                "volume": 1234,
                "rsi": 55,
                "technical_score": 60,
                "fundamental_score": 50,
                "valuation_score": 80,
                "risk_score": 85,
                "final_score": 67,
            }
        )
        after_legacy = database.get_database_v2_status()["tables"]["daily_snapshots"]
        assert before_legacy == after_legacy == 0
        assert database.get_latest_daily_price("HPG")["close"] == 21

        routes_text = (PROJECT_ROOT / "routes" / "features.py").read_text(encoding="utf-8")
        assert "get_latest_snapshot(" not in routes_text
        assert "get_snapshots(" not in routes_text
        assert "upsert_snapshot(" not in routes_text

        holdings_source = inspect.getsource(database.get_holdings)
        assert "daily_snapshots" not in holdings_source
        assert "daily_prices" in holdings_source

        import monitoring.run_eod as run_eod

        source = inspect.getsource(run_eod)
        assert "capture_symbol" not in source
        assert "from monitoring.daily_snapshot" not in source

        database.add_watchlist("FPT", "")

        run_eod.persist_eod_universe = lambda *args, **kwargs: {
            "success": True,
            "benchmarks": [],
            "stocks": [{"success": True, "symbol": "FPT"}],
            "benchmark_count": 0,
            "stock_count": 1,
            "errors": [],
        }
        run_eod.analyze_symbol = lambda symbol, sessions=5: {
            "success": True,
            "symbol": symbol,
            "analysis_date": "2026-09-08",
            "end_date": "2026-09-08",
            "window_sessions": 5,
            "return_5d": 1.0,
            "relative_strength_vnindex": 0.5,
            "relative_strength_vn30": 0.4,
            "technical_score_change": 2,
            "rsi_end": 55,
            "macd_end": 1.1,
            "macd_signal_end": 1.0,
            "max_drawdown_5d": -1,
            "final_score": 66,
        }
        run_eod.recommend = lambda analysis: {
            **analysis,
            "recommendation_version": "recommendation-v2",
            "quality_band": "GOOD",
            "tactical_state": "NEUTRAL",
            "system_action": "WATCH",
            "confidence": "MEDIUM",
        }

        result = run_eod.run_once()
        assert result["success"] is True
        assert result["legacy_capture_disabled"] is True
        assert result["captured_count"] == 0
        assert len(result["recommendations"]) == 1
        assert database.get_database_v2_status()["tables"]["daily_snapshots"] == 0

        print("PASS | post phase5 DB v2 cleanup")
        print("history_latest =", history[-1])
        print("holding =", holding)
        print("run_eod =", result)


if __name__ == "__main__":
    main()
