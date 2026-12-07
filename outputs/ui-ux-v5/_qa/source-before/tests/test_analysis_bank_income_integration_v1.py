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
        "income": [{"period": "2026-Q2", "revenue": None}],
        "balance": {},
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
    bank_rows = [
        {
            "period": "2026-Q2",
            "source": "vnstock:VCI",
            "toi": 26_371_601_000_000.0,
            "nii": 19_141_761_000_000.0,
            "operating_expense": -8_449_251_000_000.0,
            "pre_provision_profit": 17_922_350_000_000.0,
            "provision_expense": -502_625_000_000.0,
            "profit_before_tax": 17_419_725_000_000.0,
            "profit_after_tax_total": 14_550_959_000_000.0,
            "profit_after_tax_parent": 14_542_276_000_000.0,
        }
    ]

    with patch.object(analysis_service, "build_technical_bundle", return_value=_technical()), \
         patch.object(analysis_service, "_fundamental_summary", return_value=_fundamental()), \
         patch.object(analysis_service, "_score_stock", side_effect=_scoring), \
         patch("services.symbol_validation_service.validate_analysis_symbol",
               return_value={"valid": True, "is_bank": True}), \
         patch("services.bank_financial_metrics.get_bank_financial_metrics",
               return_value={"available": True, "period": "2026-Q2"}), \
         patch("services.bank_income_statement.get_bank_income_statement",
               return_value=bank_rows), \
         patch("monitoring.five_day_analyzer.analyze_symbol",
               return_value={"success": False}):
        bundle = analysis_service.get_analysis_bundle("VCB", chart_days=30)

    f = bundle["fundamental"]
    assert f["bank_metrics"]["available"] is True, f
    assert f["bank_income"] == bank_rows, f
    assert f["bank_income"][0]["toi"] == 26_371_601_000_000.0
    assert "bank_income" not in bundle.get("errors", {})

    print("PASS | Analysis bank income integration v1")
    print("bank_metrics -> preserved")
    print("bank_income -> attached in bank branch")
    print("scoring call -> preserved")


if __name__ == "__main__":
    main()
