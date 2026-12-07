from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services import bank_balance_sheet as bank_balance


def main():
    fixture = pd.DataFrame(
        [
            {"item_id": "total_assets", "2026-Q2": 2_657_441_000_000_000.0},
            {"item_id": "cash_and_precious_metals", "2026-Q2": 14_602_140_000_000.0},
            {"item_id": "balances_with_the_sbv", "2026-Q2": 73_064_280_000_000.0},
            {"item_id": "placements_with_and_loans_to_other_credit_institutions", "2026-Q2": 620_660_700_000_000.0},
            {"item_id": "loans_and_advances_to_customers", "2026-Q2": 1_758_168_000_000_000.0},
            {"item_id": "loans_and_advances_to_customers_net", "2026-Q2": 1_728_183_300_000_000.0},
            {"item_id": "less_provision_for_losses_on_loans_and_advances_to_customers", "2026-Q2": -29_984_700_000_000.0},
            {"item_id": "trading_securities_net", "2026-Q2": 20_159_540_000_000.0},
            {"item_id": "investment_securities", "2026-Q2": 154_408_800_000_000.0},
            {"item_id": "total_liabilities", "2026-Q2": 2_408_950_500_000_000.0},
            {"item_id": "due_to_gov_and_loans_from_sbv", "2026-Q2": 192_563_100_000_000.0},
            {"item_id": "deposits_and_loans_from_other_credit_institutions", "2026-Q2": 405_183_800_000_000.0},
            {"item_id": "deposits_from_customers", "2026-Q2": 1_728_821_000_000_000.0},
            {"item_id": "convertible_bonds_cds_and_other_valuable_papers_issued", "2026-Q2": 39_345_460_000_000.0},
            {"item_id": "owners_equity", "2026-Q2": 248_490_500_000_000.0},
            {"item_id": "charter_capital", "2026-Q2": 83_556_750_000_000.0},
            {"item_id": "retained_earnings", "2026-Q2": 109_894_700_000_000.0},
        ]
    )
    fixture.attrs["provider"] = "vnstock:VCI"

    service = bank_balance.get_fundamental_data_service()
    with patch.object(service, "load_table", return_value=fixture):
        rows = bank_balance.get_bank_balance_sheet("VCB", periods=1)

    assert len(rows) == 1, rows
    q2 = rows[0]

    assert q2["period"] == "2026-Q2", q2
    assert q2["source"] == "vnstock:VCI", q2
    assert q2["total_assets"] == 2_657_441_000_000_000.0, q2
    assert q2["customer_loans_gross"] == 1_758_168_000_000_000.0, q2
    assert q2["customer_loans_net"] == 1_728_183_300_000_000.0, q2
    assert q2["loan_loss_allowance"] == -29_984_700_000_000.0, q2
    assert q2["customer_deposits"] == 1_728_821_000_000_000.0, q2
    assert q2["owners_equity"] == 248_490_500_000_000.0, q2

    for forbidden in ("current_assets", "current_liabilities", "current_ratio", "debt_equity"):
        assert forbidden not in q2, (forbidden, q2)

    for forbidden in ("npl", "car", "casa", "llr"):
        assert forbidden not in q2, (forbidden, q2)

    assert q2["balance_identity_gap_pct"] is not None
    assert abs(q2["balance_identity_gap_pct"]) < 0.001, q2

    fixture_missing = fixture[fixture["item_id"] != "deposits_from_customers"].copy()
    fixture_missing.attrs["provider"] = "vnstock:VCI"
    with patch.object(service, "load_table", return_value=fixture_missing):
        missing = bank_balance.get_bank_balance_sheet("VCB", periods=1)

    assert missing[0]["customer_deposits"] is None, missing[0]

    print("PASS | bank balance sheet v1")
    print("total assets / loans / deposits / liabilities / equity -> exact VCI item_id")
    print("gross loans / net loans / loan-loss allowance -> separated")
    print("customer deposits -> funding liability, not generic debt")
    print("Current Ratio / generic D-E -> NOT USED")
    print("NPL / CAR / CASA / LLR -> NOT INFERRED")
    print("missing provider fields -> None")


if __name__ == "__main__":
    main()
