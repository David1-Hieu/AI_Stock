from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services import bank_income_statement as bank_income


def main():
    fixture = pd.DataFrame(
        [
            {
                "item_id": "total_operating_income",
                "2026-Q2": 26_371_600_000_000.0,
                "2026-Q1": 21_179_810_000_000.0,
            },
            {
                "item_id": "net_interest_income",
                "2026-Q2": 19_141_760_000_000.0,
                "2026-Q1": 17_651_080_000_000.0,
            },
            {
                "item_id": "net_fee_and_commission_income",
                "2026-Q2": 859_682_000_000.0,
                "2026-Q1": 943_415_000_000.0,
            },
            {
                "item_id": "net_gain_loss_from_foreign_currency_and_gold_dealings",
                "2026-Q2": 2_154_294_000_000.0,
                "2026-Q1": 1_677_737_000_000.0,
            },
            {
                "item_id": "net_gain_loss_from_trading_of_trading_securities",
                "2026-Q2": 94_881_000_000.0,
                "2026-Q1": -7_136_000_000.0,
            },
            {
                "item_id": "net_gain_loss_from_disposal_of_investment_securities",
                "2026-Q2": 2_522_000_000.0,
                "2026-Q1": 0.0,
            },
            {
                "item_id": "net_other_income_expenses",
                "2026-Q2": 4_058_556_000_000.0,
                "2026-Q1": 857_109_000_000.0,
            },
            {
                "item_id": "dividends_income",
                "2026-Q2": 59_905_000_000.0,
                "2026-Q1": 57_602_000_000.0,
            },
            {
                "item_id": "general_and_admin_expenses",
                "2026-Q2": -8_449_251_000_000.0,
                "2026-Q1": -6_884_055_000_000.0,
            },
            {
                "item_id": "net_operating_profit_before_allowance_for_credit_loss",
                "2026-Q2": 17_922_350_000_000.0,
                "2026-Q1": 14_295_760_000_000.0,
            },
            {
                "item_id": "provision_for_credit_losses",
                "2026-Q2": -502_625_000_000.0,
                "2026-Q1": -2_493_102_000_000.0,
            },
            {
                "item_id": "net_accounting_profit_loss_before_tax",
                "2026-Q2": 17_419_720_000_000.0,
                "2026-Q1": 11_802_650_000_000.0,
            },
            {
                "item_id": "net_profit_loss_after_tax",
                "2026-Q2": 14_550_960_000_000.0,
                "2026-Q1": 9_462_095_000_000.0,
            },
            {
                "item_id": "attributable_to_parent_company",
                "2026-Q2": 14_542_280_000_000.0,
                "2026-Q1": 9_456_566_000_000.0,
            },
        ]
    )
    fixture.attrs["provider"] = "vnstock:VCI"

    service = bank_income.get_fundamental_data_service()

    with patch.object(service, "load_table", return_value=fixture):
        rows = bank_income.get_bank_income_statement("VCB", periods=2)

    assert len(rows) == 2, rows
    assert rows[0]["period"] == "2026-Q2", rows[0]
    assert rows[0]["source"] == "vnstock:VCI", rows[0]

    q2 = rows[0]
    assert q2["toi"] == 26_371_600_000_000.0, q2
    assert q2["nii"] == 19_141_760_000_000.0, q2
    assert q2["net_fee_income"] == 859_682_000_000.0, q2
    assert q2["operating_expense"] == -8_449_251_000_000.0, q2
    assert q2["pre_provision_profit"] == 17_922_350_000_000.0, q2
    assert q2["provision_expense"] == -502_625_000_000.0, q2
    assert q2["profit_before_tax"] == 17_419_720_000_000.0, q2
    assert q2["profit_after_tax_total"] == 14_550_960_000_000.0, q2
    assert q2["profit_after_tax_parent"] == 14_542_280_000_000.0, q2

    assert "revenue" not in q2
    assert "gross_profit" not in q2

    fixture_missing = fixture[
        fixture["item_id"] != "net_fee_and_commission_income"
    ].copy()
    fixture_missing.attrs["provider"] = "vnstock:VCI"

    with patch.object(service, "load_table", return_value=fixture_missing):
        missing = bank_income.get_bank_income_statement("VCB", periods=1)

    assert missing[0]["net_fee_income"] is None, missing[0]
    assert missing[0]["toi"] == 26_371_600_000_000.0, missing[0]

    print("PASS | bank income statement v1")
    print("TOI -> explicit total_operating_income")
    print("NII / fees / FX / securities / other income -> exact VCI item_id")
    print("OPEX / pre-provision / provision / PBT -> exact VCI item_id")
    print("PAT total / PAT parent -> separated")
    print("regular-company revenue/gross_profit semantics -> NOT USED")
    print("missing bank fields -> None, not reconstructed")


if __name__ == "__main__":
    main()
