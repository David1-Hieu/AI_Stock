from __future__ import annotations

import re
import time
import logging
from services.source_diagnostics import upstream_status, source_service_notice, service_notice_message, network_failure_details
import os
import unicodedata
from functools import lru_cache
from typing import Any

import pandas as pd

ANALYSIS_SYMBOL_RE = re.compile(r"^[A-Z]{3}$")

# Fallback only. Primary bank classification is dynamic via Vnstock Reference.
_BANK_FALLBACK = {
    "ABB", "ACB", "BAB", "BID", "BVB", "CTG", "EIB", "HDB", "KLB",
    "LPB", "MBB", "MSB", "NAB", "NVB", "OCB", "PGB", "SGB", "SHB",
    "SSB", "STB", "TCB", "TPB", "VAB", "VBB", "VCB", "VIB", "VPB",
}


def _ascii(text: Any) -> str:
    value = str(text or "").strip().lower()
    value = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in value if unicodedata.category(ch) != "Mn")


def normalize_analysis_symbol(value: Any) -> str:
    return str(value or "").strip().upper()


def _to_frame(value: Any) -> pd.DataFrame:
    if isinstance(value, pd.DataFrame):
        return value.copy()
    if isinstance(value, pd.Series):
        return value.to_frame()
    if isinstance(value, list):
        return pd.DataFrame(value)
    if isinstance(value, tuple):
        return pd.DataFrame(list(value))
    if isinstance(value, dict):
        for key in ("data", "items", "records", "results"):
            nested = value.get(key)
            if isinstance(nested, (list, tuple)):
                return pd.DataFrame(list(nested))
        try:
            return pd.DataFrame(value)
        except Exception:
            return pd.DataFrame([value])
    if hasattr(value, "to_dict"):
        try:
            return pd.DataFrame(value.to_dict())
        except Exception:
            pass
    return pd.DataFrame()


def _symbol_column(df: pd.DataFrame) -> str | None:
    if df.empty:
        return None
    lower = {str(col).strip().lower(): col for col in df.columns}
    for name in ("symbol", "ticker", "code", "stock_code", "ticker_code", "stock_symbol"):
        if name in lower:
            return lower[name]
    return None


@lru_cache(maxsize=1)
def _get_listed_symbols() -> frozenset[str]:
    """Load listed equities once per Python process."""
    from services.reference_service import get_equity_listing
    frame = _to_frame(get_equity_listing())
    column = _symbol_column(frame)
    if column is None: raise RuntimeError("Danh sách mã niêm yết chưa khả dụng.")
    return frozenset(normalize_analysis_symbol(v) for v in frame[column].dropna() if ANALYSIS_SYMBOL_RE.fullmatch(normalize_analysis_symbol(v)))


def _row_looks_like_bank(row: pd.Series, symbol_col: str) -> bool:
    preferred = []
    other = []
    for col in row.index:
        if col == symbol_col:
            continue
        name = _ascii(col)
        if any(k in name for k in ("industry", "sector", "icb", "nganh")):
            preferred.append(col)
        else:
            other.append(col)

    def matches(cols: list[Any]) -> bool:
        for col in cols:
            value = _ascii(row.get(col))
            if "ngan hang" in value or value in {"bank", "banks", "banking"}:
                return True
            if "banking" in value or "commercial bank" in value:
                return True
        return False

    if matches(preferred):
        return True

    for col in other:
        name = _ascii(col)
        if any(k in name for k in ("organ_name", "company", "name")):
            value = _ascii(row.get(col))
            if "ngan hang" in value or "bank" in value:
                return True
    return False


@lru_cache(maxsize=1)
def _get_bank_symbols() -> frozenset[str]:
    """Classify banks dynamically; use a small static set only as fallback."""
    listed = set(_get_listed_symbols())
    dynamic: set[str] = set()

    try:
        from services.reference_service import get_equity_listing
        df = _to_frame(get_equity_listing())
        symbol_col = _symbol_column(df)
        if symbol_col is not None and not df.empty:
            for _, row in df.iterrows():
                symbol = normalize_analysis_symbol(row.get(symbol_col))
                if (
                    ANALYSIS_SYMBOL_RE.fullmatch(symbol)
                    and symbol in listed
                    and _row_looks_like_bank(row, symbol_col)
                ):
                    dynamic.add(symbol)
    except Exception:
        dynamic = set()

    if dynamic:
        return frozenset(dynamic)

    return frozenset(listed.intersection(_BANK_FALLBACK))


# A single replay of an idempotent profile read, never an unbounded SDK retry.
_PROFILE_ATTEMPTS = 2
_PROFILE_RETRY_DELAY = 2.0


@lru_cache(maxsize=512)
def _fhsc_symbol_exists(symbol):
    from vnstock import Reference
    started = time.monotonic()
    company = Reference("fhsc").company(symbol)
    for attempt in range(1, _PROFILE_ATTEMPTS + 1):
        try:
            frame = company.info()
        except Exception as exc:
            details = network_failure_details(exc)
            status = upstream_status(exc)
            retry = (type(exc).__name__ == "NetworkError" and status is None
                     and details["network_kind"] != "tls" and attempt < _PROFILE_ATTEMPTS)
            evidence = {**details, "phase": "reference/profile", "attempts": attempt,
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "upstream_status": status}
            from flask import g, has_request_context
            if has_request_context():
                g.profile_failure_details = evidence
            logging.getLogger(__name__).warning(
                "profile_failed symbol=%s attempt=%s/%s seconds=%.3f chain=%s transport=%s http_status=%s retry=%s",
                symbol, attempt, _PROFILE_ATTEMPTS, evidence["elapsed_seconds"],
                "->".join(details["exception_chain"]), details["transport_error"], status, retry)
            if type(exc).__name__ == "InputError" and str(getattr(exc, "code", "")) == "VNSTOCK_INPUT_SOURCE_PARAM":
                return False
            if retry:
                # Same SDK company/client; its own limiter still governs info().
                time.sleep(_PROFILE_RETRY_DELAY)
                continue
            raise
        logging.getLogger(__name__).info("profile_complete symbol=%s attempts=%s seconds=%.3f",
                                        symbol, attempt, time.monotonic() - started)
        return isinstance(frame, pd.DataFrame) and "symbol" in frame and symbol in set(frame["symbol"].astype(str).str.upper())


def _symbols_for_validation(symbol):
    try:
        return _get_listed_symbols()
    except Exception as exc:
        # FHSC supports company profiles, but not reference.equity.list.
        if type(exc).__name__ != "UnsupportedError" or os.getenv("MARKET_DATA_SOURCE", "dnse") != "fhsc":
            raise
        return frozenset([symbol]) if _fhsc_symbol_exists(symbol) else frozenset()


def validate_analysis_symbol(value: Any) -> dict[str, Any]:
    """Fast guard for the Analysis pipeline.

    No market, fundamental, technical, scoring or LLM call is made here.
    """
    symbol = normalize_analysis_symbol(value)

    if not ANALYSIS_SYMBOL_RE.fullmatch(symbol):
        return {
            "valid": False,
            "symbol": symbol,
            "exists": False,
            "is_bank": False,
            "fundamental_mode": None,
            "reason": "INVALID_FORMAT",
            "message": "Mã cổ phiếu phải gồm đúng 3 chữ cái A-Z.",
        }

    try:
        listed = _symbols_for_validation(symbol)
    except Exception as exc:
        kind = type(exc).__name__
        from flask import has_request_context,g
        logging.getLogger(__name__).warning('symbol_validation id=%s symbol=%s stage=reference/profile error=%s upstream_status=%s',getattr(g,'request_id',None) if has_request_context() else None,symbol,kind,upstream_status(exc))
        message = "Không thể kiểm tra mã từ nguồn đã cấu hình."
        if kind == "CredentialError":
            message = "Thiếu khóa truy cập nguồn. Cấu hình FHSC_API_KEY trong môi trường backend nếu đang dùng FHSC, rồi khởi động lại."
        elif kind == "AuthError":
            message = "Nguồn từ chối khóa hoặc quyền truy cập. Kiểm tra cấu hình khóa backend."
        elif kind == "NetworkError":
            message = f"Chưa kết nối được nguồn để kiểm tra {symbol}. Bạn có thể thử lại."
        elif source_service_notice(exc):
            message = service_notice_message(source_service_notice(exc), os.getenv("MARKET_DATA_SOURCE", "dnse"))
        elif upstream_status(exc) == 503:
            message = f"{os.getenv('MARKET_DATA_SOURCE', 'dnse').upper()} trả HTTP 503 ở bước hồ sơ mã; chưa thể xác thực mã. Vui lòng thử lại sau."
        return {
            "valid": False,
            "symbol": symbol,
            "exists": None,
            "is_bank": False,
            "fundamental_mode": None,
            "reason": "REFERENCE_UNAVAILABLE",
            "upstream_status":upstream_status(exc),
            "error_type":kind,
            "source_diagnostics": getattr(g, "profile_failure_details", None) if has_request_context() else None,
            "source_notice":source_service_notice(exc),
            "message": message,
        }

    if symbol not in listed:
        return {
            "valid": False,
            "symbol": symbol,
            "exists": False,
            "is_bank": False,
            "fundamental_mode": None,
            "reason": "SYMBOL_NOT_FOUND",
            "message": f"Không tìm thấy mã cổ phiếu {symbol} trong danh sách niêm yết.",
        }

    try:
        is_bank = symbol in _get_bank_symbols()
    except Exception:
        is_bank = symbol in _BANK_FALLBACK

    return {
        "valid": True,
        "symbol": symbol,
        "exists": True,
        "is_bank": bool(is_bank),
        "sector_group": "BANK" if is_bank else "NON_BANK",
        "fundamental_mode": "bank" if is_bank else "generic",
        "reason": None,
        "message": None,
    }


def clear_symbol_validation_cache() -> None:
    from services.reference_service import get_equity_listing
    get_equity_listing.cache_clear()
    _get_listed_symbols.cache_clear()
    _fhsc_symbol_exists.cache_clear()
    _get_bank_symbols.cache_clear()
