from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class FakeMarketService:
    def get_ohlcv(self, symbol: str, days: int = 260, interval: str = "1D"):
        assert interval == "1D"
        df = pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2026-09-04"),
                    "open": 10,
                    "high": 11,
                    "low": 9.5,
                    "close": 10.5,
                    "volume": 1000,
                },
                {
                    "date": pd.Timestamp("2026-09-07"),
                    "open": 10.5,
                    "high": 11.5,
                    "low": 10,
                    "close": 11,
                    "volume": 1200,
                },
                {
                    "date": pd.Timestamp("2026-09-08"),
                    "open": 11,
                    "high": 12,
                    "low": 10.8,
                    "close": 11.8,
                    "volume": 1500,
                },
            ]
        )
        df.attrs["provider"] = "vnstock" if symbol != "VNINDEX" else "dnse"
        df.attrs["provider_detail"] = "fake"
        df.attrs["route"] = "eod_index" if symbol == "VNINDEX" else "eod_stock"
        return df.tail(days).reset_index(drop=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "backfill_test.db")

        import database
        from monitoring.historical_price_backfill import backfill_many

        database.init_db()

        result = backfill_many(
            ["FPT", "VNINDEX"],
            days=260,
            delay_seconds=0,
            market_service=FakeMarketService(),
        )

        assert result["success"] is True
        assert result["completed"] == 2
        assert result["failed"] == 0

        fpt = database.get_daily_prices("FPT", 10)
        index = database.get_daily_prices("VNINDEX", 10)

        assert len(fpt) == 3
        assert len(index) == 3
        assert fpt[-1]["close"] == 11.8
        assert index[-1]["close"] == 11.8
        assert "eod_stock" in fpt[-1]["source"]
        assert "eod_index" in index[-1]["source"]

        # Idempotency: rerunning does not duplicate (symbol, trade_date).
        result2 = backfill_many(
            ["FPT", "VNINDEX"],
            days=260,
            delay_seconds=0,
            market_service=FakeMarketService(),
        )
        assert result2["success"] is True
        assert len(database.get_daily_prices("FPT", 10)) == 3
        assert len(database.get_daily_prices("VNINDEX", 10)) == 3

        status = database.get_database_v2_status()
        assert status["tables"]["daily_prices"] == 6
        assert status["tables"]["daily_snapshots"] == 0

        print("PASS | historical price backfill v1")
        print(result)
        print(status)


if __name__ == "__main__":
    main()
