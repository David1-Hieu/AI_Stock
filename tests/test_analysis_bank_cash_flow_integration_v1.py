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
        "balance": {},
        "cash_flow": [],
        "score": {"score": 0, "grade": "N/A"},
    }


def _scoring(symbol, technical, fundamental):
    return {
        "symbol": symbol,
        "final_score": 50.0,
        "components": {
            "fundamental": {"score": 68.75},
            "valuation": {"score": 65.0},
            "technical": {"score": 40.0},
            "risk": {"score": 80.0},
        },
        "eligible": True,
    }


def main():
    bank_income = [{"period": "2026-Q2", "toi": 26_371_601_000_000.0}]
    bank_balance = [{"period": "2026-Q2", "total_assets": 2_657_440_573_000_000.0}]
    bank_cash_flow = [{
        "period": "2026-Q2",
        "source": "vnstock:VCI",
        "operating_cash_flow": 95_598_248_000_000.0,
        "investing_cash_flow": -351_473_000_000.0,
        "financing_cash_flow": 0.0,
        "financing_cash_flow_validated": True,
        "net_change_in_cash": 95_246_775_000_000.0,
        "change_customer_loans": -3_241_797_000_000.0,
        "change_customer_deposits": 46_788_193_000_000.0,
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
         patch("services.bank_cash_flow.get_bank_cash_flow",
               return_value=bank_cash_flow), \
         patch("monitoring.five_day_analyzer.analyze_symbol",
               return_value={"success": False}):
        bundle = analysis_service.get_analysis_bundle("VCB", chart_days=30)

    f = bundle["fundamental"]
    assert f["bank_income"] == bank_income, f
    assert f["bank_balance"] == bank_balance, f
    assert f["bank_cash_flow"] == bank_cash_flow, f
    assert f["bank_cash_flow"][0]["operating_cash_flow"] == 95_598_248_000_000.0
    assert f["bank_cash_flow"][0]["financing_cash_flow_validated"] is True
    assert "bank_cash_flow" not in bundle.get("errors", {})

    print("PASS | Analysis bank cash flow integration v1")
    print("bank income/balance -> preserved")
    print("bank cash flow -> attached in bank branch")
    print("scoring call -> preserved")


if __name__ == "__main__":
    main()
