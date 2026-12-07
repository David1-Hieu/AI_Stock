from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import services.bank_financial_metrics as bank


class FakeService:
    def load_table(self, symbol, table_type, period, lang="vi"):
        rows = [
            ("P/E", "pe_ratio", 12.38),
            ("P/B", "pb_ratio", 2.33),
            ("EPS", "trailing_eps", 5008.22),
            ("ROE trailing", "roe_trailling", 16.72),
            ("ROA trailing", "roa_trailling", 1.60),
            ("Tỷ lệ thu nhập lãi thuần (NIM)", "net_interest_margin_nim", 0.62),
            ("CIR", "cost_income_ratio_cir", 33.44),
            ("LDR", "outstanding_loans_customer_deposits", 77.07),
            ("NII growth", "net_interest_income", 7.95),
            ("PAT growth", "profit_after_tax_for_shareholders_of_the_parent_company", 5.30),
            ("Provision growth", "provisions_for_loan_losses", 2.11),
            ("Tăng trưởng dư nợ cho vay", "deposits_from_customers", 16.33),
            ("Tăng trưởng huy động vốn khách hàng", "deposits_from_customers_2", 12.72),
        ]
        return pd.DataFrame([
            {
                "item": item,
                "item_en": None,
                "item_id": item_id,
                "2026-Q2": value,
                "2026-Q1": value - 1,
            }
            for item, item_id, value in rows
        ])


def main():
    with patch.object(bank, "get_fundamental_data_service", return_value=FakeService()):
        result = bank.get_bank_financial_metrics("VCB")

    assert result["period"] == "2026-Q2"
    assert result["nim"] == 0.62
    assert result["cir"] == 33.44
    assert result["ldr"] == 77.07
    assert result["credit_growth"] == 16.33
    assert result["deposit_growth"] == 12.72
    assert result["roe"] == 16.72
    assert result["roa"] == 1.60

    print("PASS | bank financial metrics")
    print(result)


if __name__ == "__main__":
    main()
