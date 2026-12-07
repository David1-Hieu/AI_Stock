from __future__ import annotations

import math
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def seed_prices(database, symbol: str, periods: int = 280):
    dates = pd.bdate_range("2025-01-02", periods=periods)
    for i, dt in enumerate(dates):
        # Trend + oscillation gives both gains and losses, keeping RSI well-defined.
        close = 50.0 + i * 0.03 + math.sin(i / 5.0) * 2.0
        prev = 50.0 + max(i - 1, 0) * 0.03 + math.sin(max(i - 1, 0) / 5.0) * 2.0
        open_price = prev
        high = max(open_price, close) + 0.8
        low = min(open_price, close) - 0.8
        volume = 1_000_000 + (i % 25) * 20_000

        database.upsert_daily_price(
            {
                "symbol": symbol,
                "trade_date": dt.strftime("%Y-%m-%d"),
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
                "source": "unit-test",
            }
        )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "historical_technical.db")

        import database
        from monitoring.historical_technical_backfill import build_many

        database.init_db()
        seed_prices(database, "FPT", periods=280)

        result = build_many(
            ["FPT"],
            price_history=600,
            snapshot_limit=60,
            technical_version="technical-v1-test",
        )

        assert result["success"] is True
        assert result["completed"] == 1
        item = result["results"][0]
        assert item["rows_saved"] == 60
        assert item["valid_indicator_rows"] >= 60

        rows = database.get_technical_snapshots(
            "FPT",
            limit=100,
            technical_version="technical-v1-test",
        )
        assert len(rows) == 60
        assert all(row["technical_score"] is not None for row in rows)
        assert all(row["ema200"] is not None for row in rows)

        # Idempotency: same version/date upserts instead of duplicating.
        result2 = build_many(
            ["FPT"],
            price_history=600,
            snapshot_limit=60,
            technical_version="technical-v1-test",
        )
        assert result2["success"] is True
        rows2 = database.get_technical_snapshots(
            "FPT",
            limit=100,
            technical_version="technical-v1-test",
        )
        assert len(rows2) == 60

        print("PASS | historical technical backfill v1")
        print(item)
        print("latest =", rows2[-1])


if __name__ == "__main__":
    main()
