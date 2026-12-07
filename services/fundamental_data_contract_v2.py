from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Mapping, Optional
import math
import re

CONTRACT_VERSION = "fundamental-v2"
COMPANY_TYPES = {"REGULAR", "BANK", "SECURITIES", "INSURANCE"}
CURRENT_DEFINITIONS = {
    "pe_current": "CURRENT_TTM",
    "pb_current": "CURRENT_LATEST_BVPS",
    "eps_ttm": "EPS_TTM",
    "roe_ttm": "ROE_TTM_OR_PROVIDER_SNAPSHOT",
    "roa_ttm": "ROA_TTM_OR_PROVIDER_SNAPSHOT",
}
INCOME_FIELDS = ("revenue", "gross_profit", "net_income_total", "net_income_parent")
BALANCE_FIELDS = (
    "total_assets", "total_equity", "total_debt", "cash_and_equivalents",
    "current_assets", "current_liabilities",
)
CASH_FLOW_FIELDS = (
    "operating_cash_flow", "investing_cash_flow", "financing_cash_flow",
    "capex", "free_cash_flow",
)
BANK_FIELDS = (
    "pe", "pb", "eps", "roe", "roa", "nim", "cir", "ldr",
    "nii_growth", "credit_growth", "deposit_growth", "profit_growth",
    "provision_growth", "npl", "car", "casa", "llr",
)
PERIOD_RE = re.compile(r"^(?P<year>\d{4})-Q(?P<quarter>[1-4])$")


def _num(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip().replace(",", "").replace("%", "")
        if value.lower() in {"", "none", "null", "nan", "n/a"}:
            return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) or math.isinf(number) else number


def _company_type(value: Any) -> str:
    result = str(value or "REGULAR").strip().upper()
    if result not in COMPANY_TYPES:
        raise ValueError(f"Invalid company_type: {result}")
    return result


def _period(value: Any) -> str:
    text = str(value or "").strip()
    if not PERIOD_RE.fullmatch(text):
        raise ValueError(f"Invalid quarter period {text!r}; expected YYYY-Q1..Q4")
    return text


def _period_key(value: Any) -> tuple[int, int]:
    match = PERIOD_RE.fullmatch(str(value or "").strip())
    return (int(match.group("year")), int(match.group("quarter"))) if match else (0, 0)


def _metric(value: Any, source: Any, as_of_date: Any, definition: str, validated: bool) -> Dict[str, Any]:
    return {
        "value": _num(value),
        "source": str(source or "").strip() or None,
        "as_of_date": str(as_of_date or "").strip() or None,
        "definition": str(definition or "").strip() or None,
        "validated": bool(validated),
    }


def empty_contract(symbol: str, *, company_type: str = "REGULAR") -> Dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "symbol": str(symbol or "").strip().upper(),
        "company_type": _company_type(company_type),
        "snapshot": {
            "as_of_date": None,
            "source": None,
            "metrics": {
                key: _metric(None, None, None, definition, False)
                for key, definition in CURRENT_DEFINITIONS.items()
            },
        },
        "statements": {
            "income_quarters": [],
            "balance_quarters": [],
            "cash_flow_quarters": [],
        },
        "bank_metrics": {
            "period": None,
            "source": None,
            "validated": False,
            "metrics": {key: None for key in BANK_FIELDS},
        },
        "derived": {},
        "legacy_audit": {"annual_ratio": None, "income_quarters": []},
        "validation": {
            "snapshot_validated": False,
            "statement_period_mapping_validated": False,
            "bank_metrics_validated": False,
            "notes": [],
        },
    }


def set_current_snapshot(
    canonical: Mapping[str, Any], *, as_of_date: str, source: str,
    values: Mapping[str, Any], definitions: Optional[Mapping[str, str]] = None,
    validated: bool = False,
) -> Dict[str, Any]:
    out = deepcopy(dict(canonical))
    source_text = str(source or "").strip()
    as_of_text = str(as_of_date or "").strip()
    snapshot = deepcopy(dict(out.get("snapshot") or {}))
    metrics = {}
    for key, default_def in CURRENT_DEFINITIONS.items():
        definition = str((definitions or {}).get(key) or default_def).strip()
        metrics[key] = _metric(values.get(key), source_text, as_of_text, definition, validated)
    snapshot.update({"source": source_text or None, "as_of_date": as_of_text or None, "metrics": metrics})
    out["snapshot"] = snapshot
    has_value = any(metrics[key]["value"] is not None for key in CURRENT_DEFINITIONS)
    out["validation"]["snapshot_validated"] = bool(validated and has_value and source_text and as_of_text)
    return out


def _statement_rows(rows, fields, source: str, validated: bool):
    result = []
    source_text = str(source or "").strip() or None
    for raw in rows or []:
        if not isinstance(raw, Mapping):
            continue
        row = {
            "period": _period(raw.get("period")),
            "period_type": "quarter",
            "source": source_text,
            "validated": bool(validated),
        }
        for field in fields:
            row[field] = _num(raw.get(field))
        result.append(row)
    result.sort(key=lambda x: _period_key(x["period"]), reverse=True)
    return result


def set_statement_rows(
    canonical: Mapping[str, Any], *, source: str,
    income_quarters=(), balance_quarters=(), cash_flow_quarters=(), validated: bool = False,
) -> Dict[str, Any]:
    out = deepcopy(dict(canonical))
    statements = {
        "income_quarters": _statement_rows(income_quarters, INCOME_FIELDS, source, validated),
        "balance_quarters": _statement_rows(balance_quarters, BALANCE_FIELDS, source, validated),
        "cash_flow_quarters": _statement_rows(cash_flow_quarters, CASH_FLOW_FIELDS, source, validated),
    }
    out["statements"] = statements
    all_rows = sum(statements.values(), [])
    out["validation"]["statement_period_mapping_validated"] = bool(
        validated and all_rows and all(row.get("source") for row in all_rows)
    )
    return out


def set_bank_metrics(
    canonical: Mapping[str, Any], *, period: str, source: str,
    metrics: Mapping[str, Any], validated: bool = False,
) -> Dict[str, Any]:
    out = deepcopy(dict(canonical))
    source_text = str(source or "").strip() or None
    out["bank_metrics"] = {
        "period": _period(period),
        "source": source_text,
        "validated": bool(validated),
        "metrics": {key: _num(metrics.get(key)) for key in BANK_FIELDS},
    }
    out["validation"]["bank_metrics_validated"] = bool(
        validated and source_text and out.get("company_type") == "BANK"
    )
    return out


def provider_payload_to_canonical_v2(
    symbol: str, payload: Mapping[str, Any], *, source: str, as_of_date: str,
    company_type: str = "REGULAR", validated: bool = False,
) -> Dict[str, Any]:
    """Convert an already-normalized provider payload into canonical v2.

    This function deliberately does not guess VCI/KBS raw field names. A VCI-specific
    adapter will be added only after raw Silver output is inspected and validated.
    """
    out = empty_contract(symbol, company_type=company_type)
    snapshot = payload.get("snapshot") if isinstance(payload.get("snapshot"), Mapping) else {}
    out = set_current_snapshot(
        out, as_of_date=as_of_date, source=source, values=snapshot,
        definitions=payload.get("snapshot_definitions") if isinstance(payload.get("snapshot_definitions"), Mapping) else None,
        validated=validated,
    )
    out = set_statement_rows(
        out, source=source,
        income_quarters=payload.get("income_quarters") or (),
        balance_quarters=payload.get("balance_quarters") or (),
        cash_flow_quarters=payload.get("cash_flow_quarters") or (),
        validated=validated,
    )
    bank = payload.get("bank_metrics")
    if isinstance(bank, Mapping) and bank.get("period") and isinstance(bank.get("metrics"), Mapping):
        out = set_bank_metrics(
            out, period=str(bank["period"]), source=source,
            metrics=bank["metrics"], validated=validated,
        )
    return out


def legacy_summary_to_v2_preview(
    symbol: str, legacy_summary: Optional[Mapping[str, Any]], *, company_type: str = "REGULAR",
) -> Dict[str, Any]:
    """Keep legacy values auditable without promoting annual ratios to current data."""
    out = empty_contract(symbol, company_type=company_type)
    summary = dict(legacy_summary or {})

    ratios = summary.get("ratios")
    if isinstance(ratios, list) and ratios and isinstance(ratios[0], Mapping):
        first = ratios[0]
        out["legacy_audit"]["annual_ratio"] = {
            "period": first.get("year") or first.get("period"),
            "pe": _num(first.get("pe")),
            "pb": _num(first.get("pb")),
            "eps": _num(first.get("eps")),
            "roe": _num(first.get("roe")),
            "roa": _num(first.get("roa")),
            "source": "legacy_project_ratio_year",
            "validated_as_current": False,
        }

    canonical_income = []
    income = summary.get("income")
    if isinstance(income, list):
        for raw in income:
            if not isinstance(raw, Mapping):
                continue
            period = _period(raw.get("period"))
            out["legacy_audit"]["income_quarters"].append({
                "period": period,
                "net_income_unclassified": _num(raw.get("net_income")),
                "source": "legacy_project_quarterly_income",
                "validated": False,
            })
            canonical_income.append({
                "period": period,
                "revenue": _num(raw.get("revenue")),
                "gross_profit": _num(raw.get("gross_profit")),
                "net_income_total": None,
                "net_income_parent": None,
            })

    out = set_statement_rows(
        out, source="legacy_project_quarterly_income",
        income_quarters=canonical_income, validated=False,
    )
    out["validation"]["notes"].append(
        "Legacy annual ratios are audit-only; current snapshot remains empty."
    )
    if out["legacy_audit"]["income_quarters"]:
        out["validation"]["notes"].append(
            "Legacy net_income is unclassified until total-vs-parent definition is verified."
        )
    return out


def validate_contract_v2(payload: Mapping[str, Any]) -> list[str]:
    errors = []
    if payload.get("contract_version") != CONTRACT_VERSION:
        errors.append("contract_version mismatch")
    if not str(payload.get("symbol") or "").strip():
        errors.append("symbol is required")
    if str(payload.get("company_type") or "").upper() not in COMPANY_TYPES:
        errors.append("company_type is invalid")

    snapshot = payload.get("snapshot")
    if not isinstance(snapshot, Mapping):
        return errors + ["snapshot must be a mapping"]
    metrics = snapshot.get("metrics")
    if not isinstance(metrics, Mapping):
        return errors + ["snapshot.metrics must be a mapping"]

    any_value = False
    for key in CURRENT_DEFINITIONS:
        rec = metrics.get(key)
        if not isinstance(rec, Mapping):
            errors.append(f"snapshot.metrics.{key} must be a mapping")
            continue
        if rec.get("value") is not None:
            any_value = True
            for required in ("source", "as_of_date", "definition"):
                if not rec.get(required):
                    errors.append(f"snapshot.metrics.{key}.{required} is required when value exists")
    if any_value:
        if not snapshot.get("source"):
            errors.append("snapshot.source is required when current values exist")
        if not snapshot.get("as_of_date"):
            errors.append("snapshot.as_of_date is required when current values exist")

    statements = payload.get("statements")
    if not isinstance(statements, Mapping):
        return errors + ["statements must be a mapping"]
    for name in ("income_quarters", "balance_quarters", "cash_flow_quarters"):
        rows = statements.get(name)
        if not isinstance(rows, list):
            errors.append(f"statements.{name} must be a list")
            continue
        for idx, row in enumerate(rows):
            prefix = f"statements.{name}[{idx}]"
            if not isinstance(row, Mapping):
                errors.append(f"{prefix} must be a mapping")
                continue
            if not PERIOD_RE.fullmatch(str(row.get("period") or "")):
                errors.append(f"{prefix}.period must be exact YYYY-Q1..Q4")
            if row.get("period_type") != "quarter":
                errors.append(f"{prefix}.period_type must be quarter")
            if not row.get("source"):
                errors.append(f"{prefix}.source is required")
            if "net_income" in row:
                errors.append(f"{prefix}.net_income is ambiguous; use net_income_total/net_income_parent")

    bank = payload.get("bank_metrics")
    if not isinstance(bank, Mapping):
        errors.append("bank_metrics must be a mapping")
    elif bank.get("period") is not None:
        if not PERIOD_RE.fullmatch(str(bank.get("period") or "")):
            errors.append("bank_metrics.period must be exact YYYY-Q1..Q4")
        if not bank.get("source"):
            errors.append("bank_metrics.source is required when period exists")
        if not isinstance(bank.get("metrics"), Mapping):
            errors.append("bank_metrics.metrics must be a mapping")
    return errors
