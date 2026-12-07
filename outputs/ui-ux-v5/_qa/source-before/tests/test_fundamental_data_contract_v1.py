from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.fundamental_data_contract import (
    CONTRACT_VERSION,
    legacy_summary_to_canonical_preview,
    set_validated_snapshot,
    validate_contract,
)


def main():
    legacy = {
        "ratios": [
            {
                "year": "2025-Năm",
                "pe": 15.91,
                "pb": 3.73,
                "eps": 6021.21,
                "roe": 28.30,
                "roa": 11.71,
            }
        ],
        "income": [
            {
                "period": "2026-Q2",
                "revenue": 17225507122000.0,
                "gross_profit": 6518866479000.0,
                "net_income": 2901545753000.0,
            },
            {
                "period": "2026-Q1",
                "revenue": 20258866135000.0,
                "gross_profit": 7054150330000.0,
                "net_income": 2988148563000.0,
            },
        ],
    }

    preview = legacy_summary_to_canonical_preview("FPT", legacy)

    assert preview["contract_version"] == CONTRACT_VERSION
    assert preview["symbol"] == "FPT"
    assert preview["snapshot"]["pe_current"] is None
    assert preview["snapshot"]["pb_current"] is None
    assert preview["snapshot"]["eps_ttm"] is None
    assert preview["legacy_annual_ratio"]["period"] == "2025-Năm"
    assert preview["legacy_annual_ratio"]["pe"] == 15.91
    assert preview["income_quarters"][0]["period"] == "2026-Q2"
    assert preview["income_quarters"][0]["validated"] is False
    assert validate_contract(preview) == []

    validated = set_validated_snapshot(
        preview,
        as_of_date="2026-09-09",
        source="vnstock_data:VCI:ratio_summary",
        pe_current=12.34,
        pb_current=2.56,
        eps_ttm=5900.0,
        definitions={
            "eps_ttm": "Provider EPS verified to represent trailing four quarters."
        },
    )
    assert validated["snapshot"]["pe_current"] == 12.34
    assert validated["validation"]["snapshot_validated"] is True
    assert validate_contract(validated) == []

    invalid = dict(validated)
    invalid["snapshot"] = dict(validated["snapshot"])
    invalid["snapshot"]["as_of_date"] = None
    errors = validate_contract(invalid)
    assert any("as_of_date" in e for e in errors)

    print("PASS | fundamental data contract v1")
    print("annual ratio -> audit only, never current snapshot")
    print("current P/E/P/B/EPS -> require as_of_date + source")
    print("quarterly income -> explicit period/source/validation")
    print("VCI adapter slot -> ready, but no provider switched yet")


if __name__ == "__main__":
    main()
