from __future__ import annotations

import logging
import re
from typing import Any, Iterable, Optional

import pandas as pd

logger = logging.getLogger(__name__)

_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,10}$")


def _clean(items: Iterable[Any]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()

    for item in items:
        if item is None:
            continue

        text = str(item).strip().upper()
        if not text or text in {"NAN", "NONE", "NULL"}:
            continue

        # Avoid accidentally treating company names / descriptions as symbols.
        if not _SYMBOL_RE.fullmatch(text):
            continue

        if text not in seen:
            seen.add(text)
            result.append(text)

    return result


def _extract_symbols(value: Any) -> list[str]:
    """Extract ticker symbols from common vnstock response shapes."""
    if value is None:
        return []

    if isinstance(value, pd.Series):
        return _clean(value.tolist())

    if isinstance(value, pd.DataFrame):
        if value.empty:
            return []

        lower = {str(col).strip().lower(): col for col in value.columns}

        for candidate in (
            "symbol",
            "ticker",
            "code",
            "stock_code",
            "ticker_code",
            "stock_symbol",
        ):
            source = lower.get(candidate)
            if source is not None:
                symbols = _clean(value[source].tolist())
                if symbols:
                    return symbols

        # Last-resort scan, but only accept symbol-looking values.
        best: list[str] = []
        for col in value.columns:
            symbols = _clean(value[col].tolist())
            if len(symbols) > len(best):
                best = symbols
        return best

    if isinstance(value, dict):
        for candidate in (
            "symbol",
            "ticker",
            "code",
            "stock_code",
            "ticker_code",
            "stock_symbol",
        ):
            if candidate in value:
                item = value[candidate]
                if isinstance(item, (list, tuple, set, pd.Series)):
                    symbols = _clean(item)
                else:
                    symbols = _clean([item])
                if symbols:
                    return symbols

        for wrapper in ("data", "items", "results", "records", "members"):
            if wrapper in value:
                symbols = _extract_symbols(value[wrapper])
                if symbols:
                    return symbols
        return []

    if isinstance(value, (list, tuple, set)):
        items = list(value)
        if not items:
            return []

        if isinstance(items[0], dict):
            return _extract_symbols(pd.DataFrame(items))

        return _clean(items)

    if hasattr(value, "model_dump"):
        try:
            return _extract_symbols(value.model_dump())
        except Exception:
            pass

    if hasattr(value, "to_dict"):
        try:
            return _extract_symbols(value.to_dict())
        except Exception:
            pass

    return []


def _valid_members(index: str, symbols: list[str]) -> bool:
    if not symbols:
        return False

    # VN30 should contain 30 stocks. Allow a small tolerance only so a
    # temporary source-side issue does not silently pass as a valid basket.
    if index == "VN30" and len(symbols) < 25:
        return False

    return True


from functools import lru_cache

@lru_cache(maxsize=1)
def get_equity_listing():
    import os
    from vnstock import Reference
    frame = Reference(os.getenv("MARKET_DATA_SOURCE", "dnse")).equity.list()
    if not isinstance(frame,pd.DataFrame) or frame.empty or "symbol" not in frame:
        raise ValueError("Danh sách mã từ nguồn đã cấu hình chưa khả dụng.")
    return frame

def get_index_members(index: str, fallback=None):
    import os
    source = os.getenv("REFERENCE_INDEX_SOURCE", "").strip()
    if source:
        try:
            from vnstock import Reference
            values = _extract_symbols(Reference(source).index.members(symbol=index))
            if _valid_members(index, values): return values
        except Exception as exc:
            logger.warning("Index members unavailable: %s", type(exc).__name__)
    if fallback:
        logger.warning("Dynamic index membership unavailable; using explicitly supplied fallback")
        return _clean(fallback)
    raise ValueError("Chưa có nguồn danh sách thành phần chỉ số được cấu hình.")
