from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable

import pandas as pd

from services.fundamental_data_service import get_fundamental_data_service


_PERIOD_RE = re.compile(r"^(?P<year>\d{4})-Q(?P<quarter>[1-4])(?:_\d+)?$")


def _ascii(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def _safe_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _latest_period_column(df: pd.DataFrame) -> str | None:
    candidates: list[tuple[int, int, str]] = []
    for col in df.columns:
        text = str(col).strip()
        match = _PERIOD_RE.fullmatch(text)
        if match:
            candidates.append(
                (int(match.group("year")), int(match.group("quarter")), text)
            )
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][2]


def _pick_row(
    df: pd.DataFrame,
    *,
    item_ids: Iterable[str] = (),
    item_exact: Iterable[str] = (),
    item_contains: Iterable[str] = (),
) -> pd.Series | None:
    if df.empty:
        return None

    ids = {_ascii(v) for v in item_ids}
    exact = {_ascii(v) for v in item_exact}
    contains = [_ascii(v) for v in item_contains]

    if "item_id" in df.columns and ids:
        for _, row in df.iterrows():
            if _ascii(row.get("item_id")) in ids:
                return row

    for label_col in ("item", "item_en"):
        if label_col not in df.columns:
            continue
        for _, row in df.iterrows():
            value = _ascii(row.get(label_col))
            if value in exact:
                return row

    for label_col in ("item", "item_en"):
        if label_col not in df.columns:
            continue
        for _, row in df.iterrows():
            value = _ascii(row.get(label_col))
            if value and any(token in value for token in contains):
                return row

    return None


def _value(
    df: pd.DataFrame,
    period_col: str,
    *,
    item_ids: Iterable[str] = (),
    item_exact: Iterable[str] = (),
    item_contains: Iterable[str] = (),
) -> float | None:
    row = _pick_row(
        df,
        item_ids=item_ids,
        item_exact=item_exact,
        item_contains=item_contains,
    )
    if row is None:
        return None
    return _safe_float(row.get(period_col))


def get_bank_financial_metrics(symbol: str) -> dict[str, Any]:
    """Return bank-specific metrics without changing generic fundamental scoring."""
    symbol = str(symbol or "").strip().upper()
    service = get_fundamental_data_service()
    df = service.load_table(symbol, "ratio", "quarter", "vi")

    if not isinstance(df, pd.DataFrame) or df.empty:
        return {"symbol": symbol, "period": None, "available": False}

    if {"year", "quarter", "pe", "roe"}.issubset(df.columns):
        latest = df.sort_values(["year", "quarter"], ascending=False).iloc[0]
        selected_period = f"{int(latest['year'])}-Q{int(latest['quarter'])}"
        missing_reason = None
        if all(_safe_float(latest.get(k)) is None for k in ("pe","roe")):
            annual = service.load_table(symbol,"ratio","year","vi")
            if not annual.empty and "year" in annual:
                latest = annual.sort_values("year",ascending=False).iloc[0]
                missing_reason = f"Nguồn thiếu P/E và ROE quý {selected_period}; hiển thị kỳ năm gần nhất, không tính thay thế."
                selected_period = str(int(latest['year']))
        result = {"symbol":symbol,"period":selected_period,"ratio_origin":"FHSC source-computed","roe_input_unit":"percent","roe_output_unit":"percent","period_note":missing_reason,
                "available":True, **{key:_safe_float(latest.get(key)) for key in
                ["pe","pb","eps","roe","roa","nim","cir","ldr","nii_growth","profit_growth","provision_growth","credit_growth","deposit_growth"]}}
        result["missing_reasons"] = {
            key:"FHSC ratio không có chỉ tiêu này; dự án chưa định nghĩa công thức/phạm vi và kỳ so sánh để tự tính."
            for key in ["nim","cir","ldr","nii_growth","profit_growth","provision_growth","credit_growth","deposit_growth"] if result.get(key) is None
        }
        result["metric_requirements"] = {
            "nim":{"inputs":["IS_NET_INTEREST_INCOME","average interest-earning assets"],"periods":"annualized quarter or TTM with matching average asset dates","decision_needed":"Define interest-earning asset scope and annualization/averaging convention."},
            "cir":{"inputs":["IS_OPERATING_EXPENSES","IS_TOTAL_OPERATING_INCOME"],"periods":"same quarter or same TTM","decision_needed":"Define expense sign convention and quarter versus TTM."},
            "ldr":{"inputs":["BS_LOANS_TO_CUSTOMERS_GROSS","BS_CUSTOMER_DEPOSITS"],"periods":"same balance date","decision_needed":"Confirm simple customer loan/deposit ratio versus regulatory LDR scope."},
            "nii_growth":{"inputs":["IS_NET_INTEREST_INCOME at t and comparator"],"periods":"t-1 quarter or t-4 quarters","decision_needed":"Define QoQ/YoY and nonpositive comparator policy."},
            "profit_growth":{"inputs":["IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY at t and comparator"],"periods":"t-1 quarter or t-4 quarters","decision_needed":"Confirm parent PAT versus total PAT/PBT, QoQ/YoY and base policy."},
            "credit_growth":{"inputs":["BS_LOANS_TO_CUSTOMERS_GROSS at t and comparator"],"periods":"previous quarter, prior year-end or same quarter last year","decision_needed":"Choose comparison period and gross/net loan scope."},
            "deposit_growth":{"inputs":["BS_CUSTOMER_DEPOSITS at t and comparator"],"periods":"previous quarter, prior year-end or same quarter last year","decision_needed":"Choose comparison period and funding scope."}
        }
        result["partial_assessment"] = bool(result["missing_reasons"])
        return result

    period_col = _latest_period_column(df)
    if period_col is None:
        return {"symbol": symbol, "period": None, "available": False}

    return {
        "symbol": symbol,
        "period": period_col.split("_", 1)[0],
        "available": True,
        "pe": _value(df, period_col, item_ids=("pe_ratio",)),
        "pb": _value(df, period_col, item_ids=("pb_ratio",)),
        "eps": _value(df, period_col, item_ids=("trailing_eps",)),
        "roe": _value(df, period_col, item_ids=("roe_trailling", "roe_trailing")),
        "roa": _value(df, period_col, item_ids=("roa_trailling", "roa_trailing")),
        "nim": _value(df, period_col, item_ids=("net_interest_margin_nim",)),
        "cir": _value(df, period_col, item_ids=("cost_income_ratio_cir",)),
        "ldr": _value(df, period_col, item_ids=("outstanding_loans_customer_deposits",)),
        "nii_growth": _value(df, period_col, item_ids=("net_interest_income",)),
        "profit_growth": _value(
            df,
            period_col,
            item_ids=(
                "profit_after_tax_for_shareholders_of_the_parent_company",
                "profit_before_tax",
            ),
        ),
        "provision_growth": _value(
            df,
            period_col,
            item_ids=("provisions_for_loan_losses",),
        ),
        "credit_growth": _value(
            df,
            period_col,
            item_exact=("Tăng trưởng dư nợ cho vay",),
            item_contains=("tang truong du no cho vay",),
        ),
        "deposit_growth": _value(
            df,
            period_col,
            item_exact=("Tăng trưởng huy động vốn khách hàng",),
            item_contains=("tang truong huy dong von khach hang",),
        ),
    }
