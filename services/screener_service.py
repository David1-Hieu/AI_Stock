"""Web Screener v1 service.

Purpose:
- Reuse the existing batch_collect per-symbol analysis/scoring logic.
- Do NOT invoke CLI/subprocess.
- Do NOT modify Database v2 or Recommendation v2.
- Keep web runs isolated from stock_screening_*.json so Dashboard's existing
  "latest batch screening" semantics are not overwritten by a custom web list.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Sequence

from batch_collect import (
    collect_one_symbol,
    looks_like_rate_limit,
    make_stock_row,
    safe_float,
)

from services.relative_strength_service import (
    DEFAULT_BENCHMARK as DEFAULT_RS_BENCHMARK,
    RS_VERSION,
    calculate_relative_strength_many,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BATCH_RESULTS_DIR = PROJECT_ROOT / "batch_results"
CACHE_DIR = BATCH_RESULTS_DIR / "cache"
WEB_RESULT_PATH = BATCH_RESULTS_DIR / "web_screener_latest.json"

MAX_WEB_SYMBOLS = 15
DEFAULT_WEB_DELAY_SECONDS = 0.75
WEB_SYMBOL_RE = re.compile(r"^[A-Z]{3}$")


def _now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def parse_web_symbols(raw: Any) -> List[str]:
    """Normalize comma/semicolon/space/newline separated VN stock symbols."""
    if isinstance(raw, (list, tuple)):
        parts: List[str] = []
        for value in raw:
            parts.extend(re.split(r"[\s,;]+", str(value or "")))
    else:
        parts = re.split(r"[\s,;]+", str(raw or ""))

    result: List[str] = []
    seen = set()
    invalid: List[str] = []

    for part in parts:
        symbol = str(part or "").strip().upper()
        if not symbol:
            continue
        if not WEB_SYMBOL_RE.fullmatch(symbol):
            invalid.append(symbol)
            continue
        if symbol not in seen:
            result.append(symbol)
            seen.add(symbol)

    if invalid:
        raise ValueError(
            "Mã không hợp lệ: "
            + ", ".join(invalid[:8])
            + ". Web Screener v1 nhận mã cổ phiếu 3 chữ cái, ví dụ FPT, VCB, MBB."
        )

    if not result:
        raise ValueError("Hãy nhập ít nhất 1 mã cổ phiếu.")

    if len(result) > MAX_WEB_SYMBOLS:
        raise ValueError(
            f"Web Screener v1 hỗ trợ tối đa {MAX_WEB_SYMBOLS} mã mỗi lần chạy. "
            f"Bạn đang nhập {len(result)} mã."
        )

    return result


def _ranking_key(item: Dict[str, Any]):
    return (
        1 if item.get("eligible") else 0,
        safe_float(item.get("final_score")) or 0.0,
    )


def _rank_rows(rows: List[Dict[str, Any]]) -> int:
    rows.sort(key=_ranking_key, reverse=True)
    eligible_counter = 0
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
        row["eligible_rank"] = None
        if row.get("eligible"):
            eligible_counter += 1
            row["eligible_rank"] = eligible_counter
    return eligible_counter


def _enrich_relative_strength(
    rows: List[Dict[str, Any]],
    *,
    benchmark: str = DEFAULT_RS_BENCHMARK,
) -> Dict[str, Any]:
    """Attach RS fields without changing ranking or Final Score."""
    symbols = [
        str(row.get("symbol") or "").upper().strip()
        for row in rows
        if str(row.get("symbol") or "").strip()
    ]

    for row in rows:
        row.update({
            "rs_benchmark": benchmark,
            "rs_as_of_date": None,
            "rs_1d": None,
            "rs_1w": None,
            "rs_1m": None,
            "rs_available_horizons": [],
            "rs_missing_horizons": ["1D", "1W", "1M"],
        })

    if not symbols:
        return {
            "version": RS_VERSION,
            "benchmark": benchmark,
            "coverage_count": 0,
            "errors": [],
        }

    try:
        result = calculate_relative_strength_many(
            symbols,
            benchmark=benchmark,
        )
    except Exception as exc:
        return {
            "version": RS_VERSION,
            "benchmark": benchmark,
            "coverage_count": 0,
            "errors": [{
                "symbol": "*",
                "error": f"{type(exc).__name__}: {exc}",
            }],
        }

    by_symbol = {
        str(item.get("symbol") or "").upper().strip(): item
        for item in (result.get("data") or [])
        if isinstance(item, dict)
    }

    coverage_count = 0
    for row in rows:
        symbol = str(row.get("symbol") or "").upper().strip()
        rs = by_symbol.get(symbol)
        if not rs:
            continue

        available = list(rs.get("available_horizons") or [])
        missing = list(rs.get("missing_horizons") or [])
        row.update({
            "rs_benchmark": rs.get("benchmark") or benchmark,
            "rs_as_of_date": rs.get("as_of_date"),
            "rs_1d": rs.get("rs_1d"),
            "rs_1w": rs.get("rs_1w"),
            "rs_1m": rs.get("rs_1m"),
            "rs_available_horizons": available,
            "rs_missing_horizons": missing,
        })
        if available:
            coverage_count += 1

    return {
        "version": result.get("version") or RS_VERSION,
        "benchmark": result.get("benchmark") or benchmark,
        "coverage_count": coverage_count,
        "errors": list(result.get("errors") or []),
    }


def _save_latest(payload: Dict[str, Any]) -> None:
    BATCH_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = WEB_RESULT_PATH.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(WEB_RESULT_PATH)


def latest_web_screener() -> Dict[str, Any] | None:
    if not WEB_RESULT_PATH.exists():
        return None
    try:
        payload = json.loads(WEB_RESULT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def run_web_screener(
    raw_symbols: Any,
    *,
    force_refresh: bool = False,
    delay_seconds: float = DEFAULT_WEB_DELAY_SECONDS,
) -> Dict[str, Any]:
    symbols = parse_web_symbols(raw_symbols)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    started_at = _now_iso()
    rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []
    source_notices: set[str] = set()

    delay_seconds = max(0.0, min(float(delay_seconds), 5.0))

    for index, symbol in enumerate(symbols, start=1):
        try:
            row = collect_one_symbol(
                symbol=symbol,
                cache_dir=CACHE_DIR,
                include_fundamental=True,
                force_refresh=bool(force_refresh),
            )
        except Exception as exc:
            row = make_stock_row(symbol, None, None, error=str(exc))
            row["eligible"] = False
            errors.append(
                {
                    "symbol": symbol,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            rows.append(row)

            # A web request should not sleep 65 seconds when a provider is
            # rate-limited. Return the partial result and let the user retry.
            if looks_like_rate_limit(exc):
                break
        else:
            from flask import has_request_context,g
            failures=[x for x in getattr(g,"financial_errors",[]) if x.get("symbol")==symbol] if has_request_context() else []
            if failures:
                detail="; ".join(f"{x['table']} ({x['period']}): {x['reason']}" + (f" [HTTP {x['http_status']}]" if x.get("http_status") else "") for x in failures)
                from services.source_diagnostics import service_notice_message
                notices = {service_notice_message(x["source_notice"], os.getenv("FUNDAMENTAL_DATA_SOURCE", "fhsc")) for x in failures if x.get("source_notice")}
                source_notices.update(notices)
                if notices: detail += "; " + " ".join(sorted(notices))
                row["error"]=" | ".join(x for x in [row.get("error"),"fundamental: "+detail] if x)
            rows.append(row)
            if row.get("error"):errors.append({"symbol":symbol,"error":row["error"]})

        if index < len(symbols) and delay_seconds > 0:
            time.sleep(delay_seconds)

    eligible_count = _rank_rows(rows)

    # Phase 5.5.2: RS is display/filter evidence only. It is deliberately
    # calculated after ranking so it cannot change Final Score or rank.
    rs_meta = _enrich_relative_strength(rows)

    generated_at = _now_iso()

    usable_count=sum(row.get("last_price") is not None or row.get("final_score") is not None for row in rows)
    data_status="unavailable" if not usable_count else "partial" if errors else "complete"
    payload: Dict[str, Any] = {
        "success": True,
        "data_status": data_status,
        "engine_version": "2.0",
        "web_screener_version": "1.0",
        "source": "web_screener",
        "requested_symbols": symbols,
        "processed_symbols": [row.get("symbol") for row in rows],
        "count": len(rows),
        "eligible_count": eligible_count,
        "rs_version": rs_meta.get("version"),
        "rs_benchmark": rs_meta.get("benchmark"),
        "rs_coverage_count": rs_meta.get("coverage_count", 0),
        "rs_errors": rs_meta.get("errors", []),
        "errors": errors,
        "started_at": started_at,
        "generated_at": generated_at,
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "data_warnings": sorted(source_notices) + ([] if os.getenv("FUNDAMENTAL_DATA_SOURCE", "").strip() else ["Nguồn dữ liệu cơ bản chưa được cấu hình; kết quả có thể dùng dữ liệu đã lưu hoặc thiếu chỉ tiêu."]),
        "force_refresh": bool(force_refresh),
        "data": rows,
    }

    if data_status!="unavailable":_save_latest(payload)
    return payload
