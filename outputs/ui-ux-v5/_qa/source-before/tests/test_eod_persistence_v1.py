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


class FakeMarketService:
    def __init__(self):
        self.calls = []

    def get_ohlcv(self, symbol: str, days: int, interval: str = "1D"):
        self.calls.append((symbol, days, interval))
        dates = pd.bdate_range("2024-09-02", periods=540)
        rows = []
        for i, dt in enumerate(dates):
            close = 50.0 + i * 0.03 + math.sin(i / 7.0)
            rows.append(
                {
                    "date": dt,
                    "open": close - 0.2,
                    "high": close + 0.5,
                    "low": close - 0.5,
                    "close": close,
                    "volume": 1_000_000 + i * 100,
                }
            )
        df = pd.DataFrame(rows).tail(days).reset_index(drop=True)
        df.attrs["route"] = "eod_index" if symbol in {"VNINDEX", "VN30"} else "eod_stock"
        df.attrs["provider"] = "fake"
        df.attrs["provider_detail"] = "unit-test"
        return df


def fake_fundamental(symbol: str):
    return {"symbol": symbol, "ratio": [{"pe": 10, "pb": 1.5, "roe": 18, "roa": 2}]}


def fake_bank_enricher(symbol: str, fundamental):
    return fundamental


def fake_score(symbol: str, technical, fundamental):
    return {
        "version": "2.0-test",
        "symbol": symbol,
        "final_score": 77.0,
        "grade": "B",
        "eligible": True,
        "scoring_mode": "GENERIC",
        "scoring_profile_version": "generic-v2-test",
        "components": {
            "fundamental": {"score": 70.0},
            "valuation": {"score": 80.0},
            "technical": {"score": 75.0},
            "risk": {"score": 85.0},
        },
    }


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STOCK_ANALYZE_DB"] = str(Path(tmp) / "eod_v2.db")

        import database
        from services.eod_persistence_service import persist_eod_universe

        database.init_db()
        market = FakeMarketService()

        result = persist_eod_universe(
            ["FPT"],
            benchmarks=["VNINDEX"],
            market_service=market,
            fundamental_loader=fake_fundamental,
            bank_enricher=fake_bank_enricher,
            score_func=fake_score,
        )

        assert result["success"] is True
        assert result["benchmark_count"] == 1
        assert result["stock_count"] == 1

        assert len(database.get_daily_prices("FPT", 600)) == 520
        assert len(database.get_daily_prices("VNINDEX", 300)) == 260

        tech = database.get_technical_snapshots(
            "FPT", limit=10, technical_version="technical-v1"
        )
        assert len(tech) == 1
        assert tech[-1]["technical_score"] == 75.0
        assert tech[-1]["ema200"] is not None

        scoring = database.get_latest_scoring_snapshot(
            "FPT", scoring_profile_version="generic-v2-test"
        )
        assert scoring is not None
        assert scoring["final_score"] == 77.0
        assert scoring["technical_score"] == 75.0

        # Idempotency: rerun same EOD does not duplicate versioned snapshots.
        result2 = persist_eod_universe(
            ["FPT"],
            benchmarks=["VNINDEX"],
            market_service=market,
            fundamental_loader=fake_fundamental,
            bank_enricher=fake_bank_enricher,
            score_func=fake_score,
        )
        assert result2["success"] is True
        assert len(
            database.get_technical_snapshots(
                "FPT", limit=10, technical_version="technical-v1"
            )
        ) == 1

        status = database.get_database_v2_status()
        assert status["tables"]["daily_snapshots"] == 0
        assert status["tables"]["scoring_snapshots"] == 1

        print("PASS | eod persistence v1")
        print(result)
        print(status)


if __name__ == "__main__":
    main()
