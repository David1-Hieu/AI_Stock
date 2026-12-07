from __future__ import annotations

import re
from typing import Any

import pandas as pd

from services.fundamental_data_service import get_fundamental_data_service


_PERIOD_RE = re.compile(r"^(?P<year>\d{4})-Q(?P<quarter>[1-4])(?:_\d+)?$")


BANK_INCOME_ITEM_IDS: dict[str, tuple[str, ...]] = {
    "toi": ("total_operating_income",),
    "nii": ("net_interest_income",),
    "net_fee_income": ("net_fee_and_commission_income",),
    "fx_trading_income": (
        "net_gain_loss_from_foreign_currency_and_gold_dealings",
    ),
    "trading_securities_income": (
        "net_gain_loss_from_trading_of_trading_securities",
    ),
    "investment_securities_income": (
        "net_gain_loss_from_disposal_of_investment_securities",
    ),
    "net_other_income": ("net_other_income_expenses",),
    "dividend_income": ("dividends_income",),
    "operating_expense": ("general_and_admin_expenses",),
    "pre_provision_profit": (
        "net_operating_profit_before_allowance_for_credit_loss",
    ),
    "provision_expense": ("provision_for_credit_losses",),
    "profit_before_tax": ("net_accounting_profit_loss_before_tax",),
    "profit_after_tax_total": ("net_profit_loss_after_tax",),
    "profit_after_tax_parent": ("attributable_to_parent_company",),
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


def _value_from_ids(
    rows_by_id: dict[str, pd.Series],
    period: str,
    item_ids: tuple[str, ...],
) -> float | None:
    for item_id in item_ids:
        row = rows_by_id.get(item_id)
        if row is not None:
            return _safe_float(row.get(period))
    return None


def get_bank_income_statement(
    symbol: str,
    periods: int = 4,
) -> list[dict[str, Any]]:
    """
    Return bank-specific quarterly income statement using exact provider item_ids.

    Semantics:
    - `toi` uses the provider's explicit Total Operating Income.
    - `operating_expense` and `provision_expense` preserve reported signs.
    - Total PAT and parent-attributable PAT remain separate.
    - Regular-company Net Sales / Gross Profit logic is not used.
    """
    symbol = str(symbol or "").strip().upper()
    periods = max(1, int(periods or 1))

    service = get_fundamental_data_service()
    df = service.load_table(symbol, "income", "quarter", "vi")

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
        for field, item_ids in BANK_INCOME_ITEM_IDS.items():
            row[field] = _value_from_ids(rows_by_id, period_col, item_ids)
        from services.financial_statement_ids import field_evidence
        row["field_evidence"] = field_evidence(rows_by_id, BANK_INCOME_ITEM_IDS, period_col)
        results.append(row)

    return results


def get_latest_bank_income(symbol: str) -> dict[str, Any]:
    rows = get_bank_income_statement(symbol, periods=1)
    if rows:
        return rows[0]
    return {
        "period": None,
        "source": None,
        **{field: None for field in BANK_INCOME_ITEM_IDS},
    }
