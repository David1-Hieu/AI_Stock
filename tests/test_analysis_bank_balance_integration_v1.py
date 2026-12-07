from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services import analysis_service


def _technical():
    return (
        {
            "symbol": "VCB",
            "last_price": 60.0,
            "last_date": "2026-09-10",
            "indicators": {},
            "signals": {},
            "trend": "SIDEWAY",
        },
        [],
    )


def _fundamental():
    return {
        "symbol": "VCB",
        "ratios": [],
        "income": [],
        "balance": {
            "year": "2025",
            "total_assets": 1.0,
            "total_debt": 1.0,
            "equity": 1.0,
            "cash": 1.0,
        },
        "score": {"score": 0, "grade": "N/A"},
    }


def _scoring(symbol, technical, fundamental):
    return {
        "symbol": symbol,
        "final_score": 50.0,
        "components": {},
        "eligible": True,
    }


def main():
    bank_income = [{"period": "2026-Q2", "toi": 26_371_601_000_000.0}]
    bank_balance = [{
        "period": "2026-Q2",
        "source": "vnstock:VCI",
        "total_assets": 2_657_440_573_000_000.0,
        "customer_loans_gross": 1_758_168_065_000_000.0,
        "loan_loss_allowance": -29_984_695_000_000.0,
        "customer_deposits": 1_728_820_567_000_000.0,
        "total_liabilities": 2_408_950_067_000_000.0,
        "owners_equity": 248_490_506_000_000.0,
        "investment_securities": 154_408_755_000_000.0,
        "interbank_liabilities": 405_183_825_000_000.0,
        "issued_papers": 39_345_465_000_000.0,
    }]

    with patch.object(analysis_service, "build_technical_bundle", return_value=_technical()), \
         patch.object(analysis_service, "_fundamental_summary", return_value=_fundamental()), \
         patch.object(analysis_service, "_score_stock", side_effect=_scoring), \
         patch("services.symbol_validation_service.validate_analysis_symbol",
               return_value={"valid": True, "is_bank": True}), \
         patch("services.bank_financial_metrics.get_bank_financial_metrics",
               return_value={"available": True, "period": "2026-Q2"}), \
         patch("services.bank_income_statement.get_bank_income_statement",
               return_value=bank_income), \
         patch("services.bank_balance_sheet.get_bank_balance_sheet",
               return_value=bank_balance), \
         patch("monitoring.five_day_analyzer.analyze_symbol",
               return_value={"success": False}):
        bundle = analysis_service.get_analysis_bundle("VCB", chart_days=30)

    f = bundle["fundamental"]
    assert f["bank_income"] == bank_income, f
    assert f["bank_balance"] == bank_balance, f
    assert f["bank_balance"][0]["customer_deposits"] == 1_728_820_567_000_000.0
    assert "bank_balance" not in bundle.get("errors", {})

    print("PASS | Analysis bank balance integration v1")
    print("bank income -> preserved")
    print("bank balance -> attached in bank branch")
    print("scoring call -> preserved")


if __name__ == "__main__":
    main()
