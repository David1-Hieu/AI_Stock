from __future__ import annotations

import re
from typing import Any

import pandas as pd

from services.fundamental_data_service import get_fundamental_data_service


_PERIOD_RE = re.compile(r"^(?P<year>\d{4})-Q(?P<quarter>[1-4])(?:_\d+)?$")

BANK_BALANCE_ITEM_IDS: dict[str, tuple[str, ...]] = {
    "total_assets": ("total_assets",),
    "cash_and_precious_metals": ("cash_and_precious_metals",),
    "balances_with_sbv": ("balances_with_the_sbv",),
    "interbank_assets": ("placements_with_and_loans_to_other_credit_institutions",),
    "customer_loans_gross": ("loans_and_advances_to_customers",),
    "customer_loans_net": ("loans_and_advances_to_customers_net",),
    "loan_loss_allowance": (
        "less_provision_for_losses_on_loans_and_advances_to_customers",
    ),
    "trading_securities_net": ("trading_securities_net",),
    "investment_securities": ("investment_securities",),
    "total_liabilities": ("total_liabilities",),
    "due_to_gov_and_sbv": ("due_to_gov_and_loans_from_sbv",),
    "interbank_liabilities": ("deposits_and_loans_from_other_credit_institutions",),
    "customer_deposits": ("deposits_from_customers",),
    "issued_papers": ("convertible_bonds_cds_and_other_valuable_papers_issued",),
    "owners_equity": ("owners_equity",),
    "charter_capital": ("charter_capital",),
    "retained_earnings": ("retained_earnings",),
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


def get_bank_balance_sheet(
    symbol: str,
    periods: int = 4,
) -> list[dict[str, Any]]:
    # Bank-specific quarterly balance sheet using exact provider item_ids.
    # Customer deposits are funding liabilities, not generic corporate debt.
    # No Current Ratio, generic D/E, NPL, CAR, CASA or LLR is inferred here.
    symbol = str(symbol or "").strip().upper()
    periods = max(1, int(periods or 1))

    service = get_fundamental_data_service()
    df = service.load_table(symbol, "balance", "quarter", "vi")

    if not isinstance(df, pd.DataFrame) or df.empty:
        return []

    period_cols = _period_columns(df)
    if not period_cols:
        return []

    rows_by_id = _item_id_rows(df)

    result: list[dict[str, Any]] = []
    for period_col in period_cols[:periods]:
        row: dict[str, Any] = {
            "period": period_col.split("_", 1)[0],
            "source": df.attrs.get("provider"),
        }
        for field, item_ids in BANK_BALANCE_ITEM_IDS.items():
            row[field] = _value(rows_by_id, period_col, item_ids)

        assets = row.get("total_assets")
        liabilities = row.get("total_liabilities")
        equity = row.get("owners_equity")
        if assets is not None and liabilities is not None and equity is not None and assets != 0:
            row["balance_identity_gap_pct"] = round(
                ((liabilities + equity) - assets) / abs(assets) * 100,
                6,
            )
        else:
            row["balance_identity_gap_pct"] = None

        from services.financial_statement_ids import field_evidence
        row["field_evidence"] = field_evidence(rows_by_id, BANK_BALANCE_ITEM_IDS, period_col)
        result.append(row)

    return result


def get_latest_bank_balance(symbol: str) -> dict[str, Any]:
    rows = get_bank_balance_sheet(symbol, periods=1)
    if rows:
        return rows[0]

    return {
        "period": None,
        "source": None,
        **{field: None for field in BANK_BALANCE_ITEM_IDS},
        "balance_identity_gap_pct": None,
    }
