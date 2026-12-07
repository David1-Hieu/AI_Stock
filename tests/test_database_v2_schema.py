
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "test_stock_analyze.db")

        import database

        database.init_db()

        database.upsert_instrument({
            "symbol": "FPT",
            "name": "FPT",
            "instrument_type": "STOCK",
            "sector": "TECH",
        })

        database.upsert_daily_price({
            "symbol": "FPT",
            "trade_date": "2026-09-08",
            "open": 70,
            "high": 72,
            "low": 69,
            "close": 71,
            "volume": 1000000,
            "source": "test",
        })

        database.upsert_technical_snapshot({
            "symbol": "FPT",
            "trade_date": "2026-09-08",
            "rsi": 55,
            "macd": 1.2,
            "macd_signal": 1.0,
            "technical_score": 60,
            "technical_version": "technical-v1",
        })

        database.upsert_scoring_snapshot({
            "symbol": "FPT",
            "trade_date": "2026-09-08",
            "fundamental_score": 60,
            "valuation_score": 68,
            "technical_score": 60,
            "risk_score": 79,
            "final_score": 66,
            "grade": "B",
            "eligible": True,
            "scoring_mode": "GENERIC",
            "scoring_version": "2.0",
            "scoring_profile_version": "generic-v2",
        })

        assert database.get_daily_prices("FPT", 5)[-1]["close"] == 71
        assert database.get_technical_snapshots("FPT", 5)[-1]["technical_score"] == 60
        latest = database.get_latest_scoring_snapshot("FPT")
        assert latest["final_score"] == 66
        assert latest["scoring_profile_version"] == "generic-v2"

        database.upsert_snapshot({
            "symbol": "VNINDEX",
            "trade_date": "2026-09-08",
            "open": 1800,
            "high": 1830,
            "low": 1790,
            "close": 1820,
            "volume": None,
            "rsi": None,
            "macd": None,
            "macd_signal": None,
            "ema20": None,
            "ema50": None,
            "ema200": None,
            "technical_score": None,
            "fundamental_score": None,
            "valuation_score": None,
            "risk_score": None,
            "final_score": None,
            "is_benchmark": 1,
            "captured_at": "2026-09-08T15:00:00+07:00",
        })

        migrated = database.migrate_legacy_daily_snapshots()
        assert migrated["prices"] >= 1
        assert database.get_latest_daily_price("VNINDEX")["close"] == 1820

        status = database.get_database_v2_status()
        assert "daily_prices" in status["tables"]
        assert "daily_snapshots" in status["tables"]

        print("PASS | database v2 schema")
        print(status)


if __name__ == "__main__":
    main()
