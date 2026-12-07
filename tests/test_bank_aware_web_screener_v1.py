from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import batch_collect
import services.bank_financial_metrics as bank_module
import services.symbol_validation_service as symbol_module


def technical_fixture(symbol: str, days: int = 520):
    return {
        "symbol": symbol,
        "last_price": 30.0,
        "last_date": "2026-09-09",
        "trend": "TĂNG",
        "indicators": {},
        "signals": {},
    }


def fundamental_fixture(symbol: str):
    return {
        "symbol": symbol,
        "ratios": [{"year": "2025-Năm", "pe": 10.0, "pb": 1.5, "eps": 3000.0}],
        "income": [{"period": "2026-Q2", "net_income": 1_000_000_000.0}],
        "balance": {},
    }


def bank_metrics_fixture(symbol: str):
    return {"fixture": True, "symbol": symbol, "source": "unit-test"}


def main():
    original_technical = batch_collect.get_technical_summary
    original_fundamental = batch_collect.get_fundamental_summary
    original_make_row = batch_collect.make_stock_row
    original_validate = symbol_module.validate_analysis_symbol
    original_bank = bank_module.get_bank_financial_metrics
    captured = {}

    try:
        batch_collect.get_technical_summary = technical_fixture
        batch_collect.get_fundamental_summary = fundamental_fixture

        def fake_validate(symbol):
            code = str(symbol).upper().strip()
            return {"symbol": code, "valid": True, "is_bank": code in {"VCB", "ACB", "MBB"}}

        def capture_make_row(symbol, technical, fundamental, error=None):
            captured[str(symbol).upper()] = fundamental
            return {
                "symbol": str(symbol).upper(),
                "error": error,
                "has_bank_metrics": isinstance(fundamental, dict)
                and isinstance(fundamental.get("bank_metrics"), dict),
            }

        symbol_module.validate_analysis_symbol = fake_validate
        bank_module.get_bank_financial_metrics = bank_metrics_fixture
        batch_collect.make_stock_row = capture_make_row

        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            bank_row = batch_collect.collect_one_symbol(
                "VCB", cache_dir=cache_dir, include_fundamental=True,
                force_refresh=True, technical_days=520
            )
            generic_row = batch_collect.collect_one_symbol(
                "FPT", cache_dir=cache_dir, include_fundamental=True,
                force_refresh=True, technical_days=520
            )

        assert bank_row["has_bank_metrics"] is True, bank_row
        assert generic_row["has_bank_metrics"] is False, generic_row
        assert captured["VCB"]["bank_metrics"]["fixture"] is True
        assert "bank_metrics" not in captured["FPT"]

        print("PASS | bank-aware web screener wiring v1")
        print("VCB -> bank_metrics attached before make_stock_row()/score_stock()")
        print("FPT -> generic fundamental unchanged")
        print("Production scoring engine was not modified.")

    finally:
        batch_collect.get_technical_summary = original_technical
        batch_collect.get_fundamental_summary = original_fundamental
        batch_collect.make_stock_row = original_make_row
        symbol_module.validate_analysis_symbol = original_validate
        bank_module.get_bank_financial_metrics = original_bank


if __name__ == "__main__":
    main()
