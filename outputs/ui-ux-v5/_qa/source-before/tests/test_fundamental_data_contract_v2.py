from __future__ import annotations

import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.fundamental_data_contract_v2 import (
    CONTRACT_VERSION, empty_contract, legacy_summary_to_v2_preview,
    provider_payload_to_canonical_v2, validate_contract_v2,
)


def main():
    empty = empty_contract("fpt")
    assert empty["contract_version"] == CONTRACT_VERSION
    assert empty["symbol"] == "FPT"
    assert empty["snapshot"]["metrics"]["pe_current"]["value"] is None
    assert validate_contract_v2(empty) == []

    legacy = {
        "ratios": [{"year": "2025-Năm", "pe": 15.91, "pb": 3.73, "eps": 6021.21, "roe": 28.3, "roa": 11.71}],
        "income": [
            {"period": "2026-Q2", "revenue": 17225507122000.0, "gross_profit": 6518866479000.0, "net_income": 2901545753000.0},
            {"period": "2026-Q1", "revenue": None, "gross_profit": 7054150330000.0, "net_income": 2988148563000.0},
        ],
    }
    preview = legacy_summary_to_v2_preview("FPT", legacy)
    assert preview["snapshot"]["metrics"]["pe_current"]["value"] is None
    assert preview["legacy_audit"]["annual_ratio"]["pe"] == 15.91
    assert preview["statements"]["income_quarters"][0]["period"] == "2026-Q2"
    assert preview["statements"]["income_quarters"][0]["net_income_total"] is None
    assert preview["legacy_audit"]["income_quarters"][0]["net_income_unclassified"] == 2901545753000.0
    assert preview["statements"]["income_quarters"][1]["revenue"] is None
    assert validate_contract_v2(preview) == []

    provider = {
        "snapshot": {"pe_current": 12.34, "pb_current": 2.56, "eps_ttm": 5900, "roe_ttm": 27.1, "roa_ttm": 10.8},
        "snapshot_definitions": {"eps_ttm": "VCI fixture verified as EPS TTM"},
        "income_quarters": [
            {"period": "2026-Q1", "revenue": 20258866135000, "gross_profit": 7054150330000, "net_income_total": 3050000000000, "net_income_parent": 2988148563000},
            {"period": "2026-Q2", "revenue": 17225507122000, "gross_profit": 6518866479000, "net_income_total": 2950000000000, "net_income_parent": 2901545753000},
        ],
        "balance_quarters": [{"period": "2026-Q2", "total_assets": 100, "total_equity": 50, "total_debt": 40, "cash_and_equivalents": None}],
        "cash_flow_quarters": [{"period": "2026-Q2", "operating_cash_flow": 10, "capex": 3, "free_cash_flow": 7}],
    }
    canonical = provider_payload_to_canonical_v2(
        "FPT", provider, source="vnstock_data:VCI:fixture", as_of_date="2026-09-10", validated=True,
    )
    pe = canonical["snapshot"]["metrics"]["pe_current"]
    assert pe["value"] == 12.34
    assert pe["source"] == "vnstock_data:VCI:fixture"
    assert pe["as_of_date"] == "2026-09-10"
    assert pe["definition"] == "CURRENT_TTM"
    assert pe["validated"] is True
    assert canonical["validation"]["snapshot_validated"] is True
    income = canonical["statements"]["income_quarters"]
    assert [r["period"] for r in income] == ["2026-Q2", "2026-Q1"]
    assert income[0]["net_income_total"] == 2950000000000.0
    assert income[0]["net_income_parent"] == 2901545753000.0
    assert canonical["statements"]["balance_quarters"][0]["cash_and_equivalents"] is None
    assert validate_contract_v2(canonical) == []

    invalid = deepcopy(canonical)
    invalid["snapshot"]["metrics"]["pe_current"]["source"] = None
    assert any("pe_current.source" in e for e in validate_contract_v2(invalid))

    ambiguous = deepcopy(canonical)
    ambiguous["statements"]["income_quarters"][0]["net_income"] = 123
    assert any("net_income is ambiguous" in e for e in validate_contract_v2(ambiguous))

    bad = deepcopy(provider)
    bad["income_quarters"] = [{"period": "Q2/2026", "revenue": 1}]
    try:
        provider_payload_to_canonical_v2("FPT", bad, source="fixture", as_of_date="2026-09-10")
    except ValueError as exc:
        assert "YYYY-Q1..Q4" in str(exc)
    else:
        raise AssertionError("invalid quarter format should fail")

    bank = provider_payload_to_canonical_v2(
        "VCB",
        {
            "snapshot": {"pe_current": 12, "pb_current": 2, "eps_ttm": 5000, "roe_ttm": 16.7, "roa_ttm": 1.6},
            "bank_metrics": {"period": "2026-Q2", "metrics": {"nim": 0.62, "cir": 33.44, "ldr": 77.07}},
        },
        source="vnstock_data:VCI:fixture", as_of_date="2026-09-10", company_type="BANK", validated=True,
    )
    assert bank["company_type"] == "BANK"
    assert bank["bank_metrics"]["metrics"]["nim"] == 0.62
    assert bank["validation"]["bank_metrics_validated"] is True
    assert validate_contract_v2(bank) == []

    print("PASS | fundamental data contract v2")
    print("legacy annual ratio -> audit only")
    print("current metrics -> value/source/as_of/definition/validated")
    print("quarter mapping -> exact YYYY-Qn")
    print("missing -> None")
    print("net income -> total and parent separated")
    print("bank metrics -> sector-specific canonical payload")
    print("production provider/scoring/UI -> NOT SWITCHED")


if __name__ == "__main__":
    main()
