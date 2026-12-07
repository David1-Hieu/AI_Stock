from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _fake_ohlcv(rows: int = 540) -> pd.DataFrame:
    dates = pd.bdate_range("2024-01-02", periods=rows)
    return pd.DataFrame(
        {
            "date": dates,
            "open": [10.0 + i * 0.01 for i in range(rows)],
            "high": [10.5 + i * 0.01 for i in range(rows)],
            "low": [9.5 + i * 0.01 for i in range(rows)],
            "close": [10.1 + i * 0.01 for i in range(rows)],
            "volume": [1_000_000 + i for i in range(rows)],
        }
    )


class FakeMarketService:
    def __init__(self):
        self.calls = []

    def get_ohlcv(self, symbol: str, days: int, interval: str = "1D"):
        self.calls.append((symbol, days, interval))
        return _fake_ohlcv(max(days, 540)).tail(days).reset_index(drop=True)


def main():
    import technical
    import batch_collect
    from services import analysis_service

    assert technical.CANONICAL_TECHNICAL_HISTORY_ROWS == 520

    fake = FakeMarketService()
    original_get_service = technical.get_market_data_service
    technical.get_market_data_service = lambda: fake
    try:
        df = technical.load_ohlcv("FPT", days=260)
    finally:
        technical.get_market_data_service = original_get_service

    assert len(df) == 520
    assert fake.calls[-1][1] == 520

    summary_default = inspect.signature(
        technical.get_technical_summary
    ).parameters["days"].default
    assert summary_default == 520

    collect_one_default = inspect.signature(
        batch_collect.collect_one_symbol
    ).parameters["technical_days"].default
    collect_many_default = inspect.signature(
        batch_collect.collect_many
    ).parameters["technical_days"].default
    assert collect_one_default == 520
    assert collect_many_default == 520

    parser_default = batch_collect.build_arg_parser().parse_args([]).technical_days
    assert parser_default == 520

    analysis_source = inspect.getsource(analysis_service.build_technical_bundle)
    assert "CANONICAL_TECHNICAL_HISTORY_ROWS" in analysis_source

    print("PASS | canonical technical history v1")
    print("canonical_rows =", technical.CANONICAL_TECHNICAL_HISTORY_ROWS)
    print("load_ohlcv requested 260 -> actual", fake.calls[-1][1])
    print("batch defaults =", collect_one_default, collect_many_default, parser_default)


if __name__ == "__main__":
    main()
