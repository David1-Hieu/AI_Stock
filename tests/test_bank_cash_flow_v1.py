from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services import bank_cash_flow


def main():
    fixture = pd.DataFrame(
        [
            {"item_id": "operating_profit_loss_before_changes_in_working_capital", "2026-Q2": 17_526_770_000_000.0},
            {"item_id": "net_cash_from_operating_activities", "2026-Q2": 95_598_250_000_000.0},
            {"item_id": "net_cash_from_investing_activities", "2026-Q2": -351_473_000_000.0},
            {"item_id": "net_increase_decrease_in_cash_and_cash_equivalents", "2026-Q2": 0.0},
            {"item_id": "purchases_of_fixed_assets_and_other_long_term_assets", "2026-Q2": -372_005_000_000.0},
            {"item_id": "cash_and_cash_equivalents_at_the_beginning_of_period", "2026-Q2": 576_792_900_000_000.0},
            {"item_id": "cash_and_cash_equivalents_at_end_of_the_period", "2026-Q2": 672_039_677_000_000.0},
            {"item_id": "effect_of_foreign_exchange_differences", "2026-Q2": 0.0},
            {"item_id": "increase_decrease_in_loans_and_advances_to_customers", "2026-Q2": -3_241_797_000_000.0},
            {"item_id": "increase_decrease_in_deposits_from_customers", "2026-Q2": 46_788_190_000_000.0},
            {"item_id": "increase_decrease_in_placements_with_and_loans_to_other_credit_institutions", "2026-Q2": -1_205_918_000_000.0},
            {"item_id": "increase_decrease_in_placements_and_loans_from_other_credit_institutions", "2026-Q2": 37_999_250_000_000.0},
            {"item_id": "increase_decrease_in_valuable_papers_issued", "2026-Q2": 10_250_620_000_000.0},
        ]
    )
    fixture.attrs["provider"] = "vnstock:VCI"

    service = bank_cash_flow.get_fundamental_data_service()
    with patch.object(service, "load_table", return_value=fixture):
        rows = bank_cash_flow.get_bank_cash_flow("VCB", periods=1)

    assert len(rows) == 1, rows
    q2 = rows[0]

    # Critical semantic distinction discovered in the audit:
    assert q2["operating_profit_before_working_capital"] == 17_526_770_000_000.0, q2
    assert q2["operating_cash_flow"] == 95_598_250_000_000.0, q2
    assert q2["operating_cash_flow"] != q2["operating_profit_before_working_capital"], q2

    assert q2["investing_cash_flow"] == -351_473_000_000.0, q2
    assert q2["financing_cash_flow_candidate"] == 0.0, q2
    assert q2["financing_cash_flow"] == 0.0, q2
    assert q2["financing_cash_flow_validated"] is True, q2
    assert q2["net_change_in_cash"] == 95_246_777_000_000.0, q2
    assert q2["cash_reconciliation_gap"] == 0.0, q2

    assert q2["capex"] == -372_005_000_000.0, q2
    assert "free_cash_flow" not in q2, q2

    # Bad candidate must not be promoted to CFF when cash does not reconcile.
    bad = fixture.copy()
    bad.loc[
        bad["item_id"] == "net_increase_decrease_in_cash_and_cash_equivalents",
        "2026-Q2",
    ] = 20_000_000_000_000.0
    bad.attrs["provider"] = "vnstock:VCI"

    with patch.object(service, "load_table", return_value=bad):
        bad_rows = bank_cash_flow.get_bank_cash_flow("VCB", periods=1)

    bad_q2 = bad_rows[0]
    assert bad_q2["financing_cash_flow"] is None, bad_q2
    assert bad_q2["financing_cash_flow_validated"] is False, bad_q2
    assert bad_q2["cash_reconciliation_gap_pct"] > 0.01, bad_q2

    print("PASS | bank cash flow v1")
    print("CFO -> exact net_cash_from_operating_activities")
    print("CFI -> exact net_cash_from_investing_activities")
    print("CFF candidate -> accepted only after cash reconciliation")
    print("net change in cash -> derived from end cash - begin cash")
    print("CAPEX -> informational only")
    print("conventional bank FCF -> NOT CALCULATED")


if __name__ == "__main__":
    main()
