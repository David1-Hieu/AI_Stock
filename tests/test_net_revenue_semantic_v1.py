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
            "Doanh thu bán hàng và cung cấp dịch vụ": 55_557_246_174_000.0,
            "Doanh thu thuần": 55_158_902_300_000.0,
            "Lợi nhuận gộp": 10_487_787_193_000.0,
            "Lợi nhuận sau thuế": 6_424_474_267_000.0,
        },
        {
            "period": "2026-Q1",
            "Doanh thu bán hàng và cung cấp dịch vụ": 53_312_910_000_000.0,
            "Doanh thu thuần": 52_900_850_000_000.0,
            "Lợi nhuận gộp": 8_365_000_000_000.0,
            "Lợi nhuận sau thuế": 9_056_000_000_000.0,
        },
    ])

    with patch.object(fundamental, "_load_finance_table", return_value=fixture):
        rows = fundamental.get_income_statement("HPG", periods=2)

    assert len(rows) == 2
    assert rows[0]["period"] == "2026-Q2"
    assert rows[0]["revenue"] == 55_158_902_300_000.0, rows[0]
    assert rows[0]["revenue"] != 55_557_246_174_000.0
    assert rows[1]["revenue"] == 52_900_850_000_000.0

    print("PASS | net revenue semantic v1")
    print("revenue -> net sales / doanh thu thuan when available")
    print("gross sales -> fallback only")

if __name__ == "__main__":
    main()
