from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import fundamental


def main():
    fixture = pd.DataFrame([
        {
            "period": "2026-Q2",
            "Doanh thu thuần": 55_158_902_298_901.0,
            "Lợi nhuận gộp": 10_487_787_193_431.0,
            "Lãi/(lỗ) thuần sau thuế": 6_424_474_267_000.0,
            "Lợi nhuận của Cổ đông của Công ty mẹ": 6_371_019_000_000.0,
        },
        {
            "period": "2026-Q1",
            "Doanh thu thuần": 52_900_847_302_653.0,
            "Lợi nhuận gộp": 8_365_068_607_995.0,
            "Lãi/(lỗ) thuần sau thuế": 9_055_918_000_000.0,
            "Lợi nhuận của Cổ đông của Công ty mẹ": 8_994_003_000_000.0,
        },
        {
            "period": "2025-Q2",
            "Doanh thu thuần": 35_907_000_000_000.0,
            "Lợi nhuận gộp": 5_000_000_000_000.0,
            "Lãi/(lỗ) thuần sau thuế": 4_265_000_000_000.0,
            "Lợi nhuận của Cổ đông của Công ty mẹ": 4_200_000_000_000.0,
        },
    ])

    with patch.object(fundamental, "_load_finance_table", return_value=fixture):
        rows = fundamental.get_income_statement("HPG", periods=3)

    assert len(rows) == 3

    q2 = rows[0]
    assert q2["period"] == "2026-Q2"
    assert q2["net_income_total"] == 6_424_474_267_000.0, q2
    assert q2["net_income_parent"] == 6_371_019_000_000.0, q2
    assert q2["net_income"] == q2["net_income_total"]

    # This specifically proves key_to_row was rebuilt correctly.
    expected_revenue_yoy = round(
        (55_158_902_298_901.0 - 35_907_000_000_000.0)
        / 35_907_000_000_000.0
        * 100,
        2,
    )
    expected_profit_yoy = round(
        (6_424_474_267_000.0 - 4_265_000_000_000.0)
        / 4_265_000_000_000.0
        * 100,
        2,
    )
    assert q2["revenue_growth_yoy"] == expected_revenue_yoy, q2
    assert q2["profit_growth_yoy"] == expected_profit_yoy, q2

    print("PASS | VCI net income semantic v1")
    print("net_income_total -> Net profit/(loss) after tax")
    print("net_income_parent -> Attributable to parent company")
    print("legacy net_income -> total PAT")
    print("prior-year quarter map -> restored")
    print("YoY lookup -> working")


if __name__ == "__main__":
    main()
