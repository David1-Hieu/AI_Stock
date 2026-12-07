from __future__ import annotations

import re
from typing import Any

import pandas as pd

from services.fundamental_data_service import get_fundamental_data_service


_PERIOD_RE = re.compile(r"^(?P<year>\d{4})-Q(?P<quarter>[1-4])(?:_\d+)?$")

BANK_CASH_FLOW_ITEM_IDS: dict[str, tuple[str, ...]] = {
    "operating_profit_before_working_capital": (
        "operating_profit_loss_before_changes_in_working_capital",
    ),
    "operating_cash_flow": (
        "net_cash_from_operating_activities",
    ),
    "investing_cash_flow": (
        "net_cash_from_investing_activities",
    ),
    # VCI Community currently maps this row as
    # `net_increase_decrease_in_cash_and_cash_equivalents`, but the bank audit
    # shows it behaves as the financing cash-flow subtotal. We therefore expose
    # it first as a candidate and accept it as CFF only when the cash identity
    # reconciles for that period.
    "financing_cash_flow_candidate": (
        "net_increase_decrease_in_cash_and_cash_equivalents",
    ),
    "financing_cash_flow_explicit": ("CF_NET_CASH_FLOWS_FROM_FINANCING_ACTIVITIES",),
    "capex": (
        "purchases_of_fixed_assets_and_other_long_term_assets",
    ),
    "cash_begin": (
        "cash_and_cash_equivalents_at_the_beginning_of_period",
    ),
    "cash_end": (
        "cash_and_cash_equivalents_at_end_of_the_period",
    ),
    "fx_effect": (
        "effect_of_foreign_exchange_differences",
    ),
    "change_customer_loans": (
        "increase_decrease_in_loans_and_advances_to_customers",
    ),
    "change_customer_deposits": (
        "increase_decrease_in_deposits_from_customers",
    ),
    "change_interbank_assets": (
        "increase_decrease_in_placements_with_and_loans_to_other_credit_institutions",
    ),
    "change_interbank_liabilities": (
        "increase_decrease_in_placements_and_loans_from_other_credit_institutions",
    ),
    "change_issued_papers": (
        "increase_decrease_in_valuable_papers_issued",
    ),
}


def _safe_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _period_columns(df: pd.DataFrame) -> list[str]:
    periods: list[tuple[int, int, str]] = []
    for col in df.columns:
        text = str(col).strip()
        match = _PERIOD_RE.fullmatch(text)
        if match:
            periods.append(
                (
                    int(match.group("year")),
                    int(match.group("quarter")),
                    text,
                )
            )
    periods.sort(reverse=True)
    return [text for _, _, text in periods]


def _item_id_rows(df: pd.DataFrame) -> dict[str, pd.Series]:
    from services.financial_statement_ids import statement_rows
    return statement_rows(df)


def _value(
    rows_by_id: dict[str, pd.Series],
    period_col: str,
    item_ids: tuple[str, ...],
) -> float | None:
    for item_id in item_ids:
        row = rows_by_id.get(item_id)
        if row is not None:
            return _safe_float(row.get(period_col))
    return None


def _reconcile_financing_candidate(row: dict[str, Any]) -> None:
    begin = row.get("cash_begin")
    end = row.get("cash_end")
    cfo = row.get("operating_cash_flow")
    cfi = row.get("investing_cash_flow")
    candidate = row.get("financing_cash_flow_candidate")
    fx = row.get("fx_effect")

    row["net_change_in_cash"] = (
        end - begin
        if begin is not None and end is not None
        else None
    )

    if None in (begin, end, cfo, cfi, candidate):
        row["financing_cash_flow"] = None
        row["financing_cash_flow_validated"] = False
        row["cash_reconciliation_gap"] = None
        row["cash_reconciliation_gap_pct"] = None
        return

    fx_value = 0.0 if fx is None else float(fx)
    expected_change = float(cfo) + float(cfi) + float(candidate) + fx_value
    actual_change = float(end) - float(begin)
    gap = actual_change - expected_change

    denominator = max(
        abs(actual_change),
        abs(float(cfo)),
        abs(float(cfi)),
        abs(float(candidate)),
        1.0,
    )
    gap_pct = abs(gap) / denominator * 100.0

    # 0.01% allows small provider rounding differences while still rejecting
    # a semantically wrong subtotal by a wide margin.
    validated = gap_pct <= 0.01

    row["financing_cash_flow"] = float(candidate) if validated else None
    row["financing_cash_flow_validated"] = validated
    row["cash_reconciliation_gap"] = round(gap, 2)
    row["cash_reconciliation_gap_pct"] = round(gap_pct, 8)


def get_bank_cash_flow(
    symbol: str,
    periods: int = 4,
) -> list[dict[str, Any]]:
    # Bank-specific quarterly cash-flow semantics.
    #
    # Important:
    # - CFO is the explicit `net_cash_from_operating_activities`, NOT operating
    #   profit before working-capital changes.
    # - CFI is the explicit provider investing subtotal.
    # - The current VCI bank mapping has no explicit `net_cash_from_financing...`
    #   item_id. A provider row mapped as net change in cash is accepted as CFF
    #   only when it reconciles Beginning Cash -> Ending Cash.
    # - CAPEX is reported as raw information only. No bank FCF is calculated.
    symbol = str(symbol or "").strip().upper()
    periods = max(1, int(periods or 1))

    service = get_fundamental_data_service()
    df = service.load_table(symbol, "cash_flow", "quarter", "vi")

    if not isinstance(df, pd.DataFrame) or df.empty:
        return []

    period_cols = _period_columns(df)
    if not period_cols:
        return []

    rows_by_id = _item_id_rows(df)
    results: list[dict[str, Any]] = []

    for period_col in period_cols[:periods]:
        row: dict[str, Any] = {
            "period": period_col.split("_", 1)[0],
            "source": df.attrs.get("provider"),
        }
        for field, item_ids in BANK_CASH_FLOW_ITEM_IDS.items():
            row[field] = _value(rows_by_id, period_col, item_ids)

        _reconcile_financing_candidate(row)
        if row.get("financing_cash_flow_explicit") is not None:
            explicit_check = dict(row, financing_cash_flow_candidate=row["financing_cash_flow_explicit"])
            _reconcile_financing_candidate(explicit_check)
            for key in ("financing_cash_flow_validated","cash_reconciliation_gap","cash_reconciliation_gap_pct"):
                row[key] = explicit_check[key]
            row["financing_cash_flow"] = row["financing_cash_flow_explicit"]
            row["financing_cash_flow_origin"] = "CF_NET_CASH_FLOWS_FROM_FINANCING_ACTIVITIES"


        # Deliberately do not expose conventional FCF for banks.
        from services.financial_statement_ids import field_evidence
        row["field_evidence"] = field_evidence(rows_by_id, BANK_CASH_FLOW_ITEM_IDS, period_col)
        results.append(row)

    return results


def get_latest_bank_cash_flow(symbol: str) -> dict[str, Any]:
    rows = get_bank_cash_flow(symbol, periods=1)
    return rows[0] if rows else {
        "period": None,
        "source": None,
        **{field: None for field in BANK_CASH_FLOW_ITEM_IDS},
        "net_change_in_cash": None,
        "financing_cash_flow": None,
        "financing_cash_flow_validated": False,
        "cash_reconciliation_gap": None,
        "cash_reconciliation_gap_pct": None,
    }
