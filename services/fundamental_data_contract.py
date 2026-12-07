from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Mapping, Optional

CONTRACT_VERSION = "fundamental-contract-v1"

FIELD_SPEC: Dict[str, Dict[str, Any]] = {
    "pe_current": {
        "label": "P/E hiện tại",
        "unit": "x",
        "definition": "Current market price divided by EPS using the same provider/methodology timestamp.",
        "time_semantics": "snapshot",
        "required_metadata": ["as_of_date", "source", "definition"],
        "target_provider_mapping": "VCI ratio_summary().pe (candidate; validate before production)",
    },
    "pb_current": {
        "label": "P/B hiện tại",
        "unit": "x",
        "definition": "Current market price divided by latest book value per share using a consistent provider methodology.",
        "time_semantics": "snapshot",
        "required_metadata": ["as_of_date", "source", "definition"],
        "target_provider_mapping": "VCI ratio_summary().pb (candidate; validate before production)",
    },
    "eps_ttm": {
        "label": "EPS TTM",
        "unit": "VND/share",
        "definition": "Earnings per share for the trailing four reported quarters.",
        "time_semantics": "trailing_4q",
        "required_metadata": ["as_of_date", "source", "definition"],
        "target_provider_mapping": "VCI snapshot EPS only after confirming provider definition is TTM",
    },
    "roe_ttm": {
        "label": "ROE TTM",
        "unit": "%",
        "definition": "Return on equity for trailing four quarters / provider trailing methodology.",
        "time_semantics": "trailing_4q",
        "required_metadata": ["as_of_date", "source", "definition"],
    },
    "roa_ttm": {
        "label": "ROA TTM",
        "unit": "%",
        "definition": "Return on assets for trailing four quarters / provider trailing methodology.",
        "time_semantics": "trailing_4q",
        "required_metadata": ["as_of_date", "source", "definition"],
    },
    "revenue_quarter": {
        "label": "Doanh thu quý",
        "unit": "VND",
        "definition": "Reported standalone-quarter revenue for the exact quarter shown.",
        "time_semantics": "quarter",
        "required_metadata": ["period", "source", "definition"],
    },
    "gross_profit_quarter": {
        "label": "Lợi nhuận gộp quý",
        "unit": "VND",
        "definition": "Reported standalone-quarter gross profit for the exact quarter shown.",
        "time_semantics": "quarter",
        "required_metadata": ["period", "source", "definition"],
    },
    "net_income_quarter": {
        "label": "Lợi nhuận sau thuế quý",
        "unit": "VND",
        "definition": (
            "Quarterly profit after tax. Provider mapping must explicitly state whether "
            "this is total PAT or PAT attributable to parent shareholders."
        ),
        "time_semantics": "quarter",
        "required_metadata": ["period", "source", "definition"],
    },
}


def empty_snapshot(symbol: str) -> Dict[str, Any]:
    return {
        "symbol": str(symbol or "").upper().strip(),
        "contract_version": CONTRACT_VERSION,
        "snapshot": {
            "as_of_date": None,
            "source": None,
            "pe_current": None,
            "pb_current": None,
            "eps_ttm": None,
            "roe_ttm": None,
            "roa_ttm": None,
            "definitions": {
                "pe_current": FIELD_SPEC["pe_current"]["definition"],
                "pb_current": FIELD_SPEC["pb_current"]["definition"],
                "eps_ttm": FIELD_SPEC["eps_ttm"]["definition"],
                "roe_ttm": FIELD_SPEC["roe_ttm"]["definition"],
                "roa_ttm": FIELD_SPEC["roa_ttm"]["definition"],
            },
        },
        "income_quarters": [],
        "legacy_annual_ratio": None,
        "validation": {
            "snapshot_validated": False,
            "income_period_mapping_validated": False,
            "notes": [],
        },
    }


def legacy_summary_to_canonical_preview(
    symbol: str,
    legacy_summary: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    result = empty_snapshot(symbol)
    summary = dict(legacy_summary or {})

    ratios = summary.get("ratios")
    if isinstance(ratios, list) and ratios and isinstance(ratios[0], Mapping):
        first = dict(ratios[0])
        result["legacy_annual_ratio"] = {
            "period": first.get("year") or first.get("period"),
            "pe": first.get("pe"),
            "pb": first.get("pb"),
            "eps": first.get("eps"),
            "roe": first.get("roe"),
            "roa": first.get("roa"),
            "source": "legacy_project_ratio_year",
            "definition": (
                "Legacy annual ratio row. Kept only for audit/history; "
                "must not be presented as current valuation."
            ),
        }
        result["validation"]["notes"].append(
            "Legacy annual ratio detected; current valuation fields intentionally left None."
        )

    income = summary.get("income")
    if isinstance(income, list):
        for row in income:
            if not isinstance(row, Mapping):
                continue
            result["income_quarters"].append(
                {
                    "period": row.get("period"),
                    "revenue": row.get("revenue"),
                    "gross_profit": row.get("gross_profit"),
                    "net_income": row.get("net_income"),
                    "source": "legacy_project_quarterly_income",
                    "definition": {
                        "revenue": FIELD_SPEC["revenue_quarter"]["definition"],
                        "gross_profit": FIELD_SPEC["gross_profit_quarter"]["definition"],
                        "net_income": FIELD_SPEC["net_income_quarter"]["definition"],
                    },
                    "validated": False,
                }
            )

    return result


def set_validated_snapshot(
    canonical: Mapping[str, Any],
    *,
    as_of_date: str,
    source: str,
    pe_current: Any = None,
    pb_current: Any = None,
    eps_ttm: Any = None,
    roe_ttm: Any = None,
    roa_ttm: Any = None,
    definitions: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    out = deepcopy(dict(canonical))
    snap = dict(out.get("snapshot") or {})
    snap.update(
        {
            "as_of_date": str(as_of_date or "").strip() or None,
            "source": str(source or "").strip() or None,
            "pe_current": pe_current,
            "pb_current": pb_current,
            "eps_ttm": eps_ttm,
            "roe_ttm": roe_ttm,
            "roa_ttm": roa_ttm,
        }
    )
    merged_definitions = dict(snap.get("definitions") or {})
    if definitions:
        merged_definitions.update(dict(definitions))
    snap["definitions"] = merged_definitions
    out["snapshot"] = snap

    validation = dict(out.get("validation") or {})
    validation["snapshot_validated"] = bool(snap["as_of_date"] and snap["source"])
    out["validation"] = validation
    return out


def validate_contract(payload: Mapping[str, Any]) -> List[str]:
    errors: List[str] = []
    if payload.get("contract_version") != CONTRACT_VERSION:
        errors.append("contract_version mismatch")

    symbol = str(payload.get("symbol") or "").strip()
    if not symbol:
        errors.append("symbol is required")

    snap = payload.get("snapshot")
    if not isinstance(snap, Mapping):
        errors.append("snapshot must be a mapping")
        return errors

    has_current_value = any(
        snap.get(key) is not None
        for key in ("pe_current", "pb_current", "eps_ttm", "roe_ttm", "roa_ttm")
    )
    if has_current_value:
        if not snap.get("as_of_date"):
            errors.append("snapshot.as_of_date is required when current values exist")
        if not snap.get("source"):
            errors.append("snapshot.source is required when current values exist")

    income = payload.get("income_quarters")
    if not isinstance(income, list):
        errors.append("income_quarters must be a list")
    else:
        for idx, row in enumerate(income):
            if not isinstance(row, Mapping):
                errors.append(f"income_quarters[{idx}] must be a mapping")
                continue
            if not row.get("period"):
                errors.append(f"income_quarters[{idx}].period is required")
            if not row.get("source"):
                errors.append(f"income_quarters[{idx}].source is required")

    return errors
