from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

import pandas as pd

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _safe_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _round_or_none(value: Any, digits: int = 2) -> float | None:
    value = _safe_float(value)
    return round(value, digits) if value is not None else None


def _format_date(value: Any) -> str:
    try:
        return pd.to_datetime(value).strftime("%Y-%m-%d")
    except Exception:
        return str(value)


def _technical_module():
    try:
        from analysis import technical as technical_module  # type: ignore
    except Exception:
        import technical as technical_module  # type: ignore
    return technical_module


def _fundamental_summary(symbol: str) -> Dict[str, Any]:
    try:
        from analysis.fundamental import get_fundamental_summary  # type: ignore
    except Exception:
        from fundamental import get_fundamental_summary  # type: ignore
    return get_fundamental_summary(symbol)


def _score_stock(symbol: str, technical: Dict[str, Any] | None, fundamental: Dict[str, Any] | None) -> Dict[str, Any]:
    from screening.scoring_engine import score_stock

    return score_stock(symbol, technical, fundamental)


def build_technical_bundle(symbol: str, chart_days: int = 90, *, history_frame=None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Load OHLCV once and derive both technical summary and chart data.

    The previous Analysis page requested `/api/raw-analysis?...technical` and
    `/api/chart/...` in parallel. Those endpoints independently downloaded the same
    OHLCV history, while `get_technical_summary()` could make a second history call
    for EMA200. This service makes one sufficiently-long history request and reuses
    it for indicators, signals and the chart.
    """
    symbol = str(symbol).strip().upper()
    chart_days = max(30, min(int(chart_days), 240))
    technical = _technical_module()

    # Need >200 valid sessions for EMA200. Use a buffer so holidays/missing rows do
    # not leave the indicator frame empty.
    history_days = max(
        int(getattr(technical, "CANONICAL_TECHNICAL_HISTORY_ROWS", 520)),
        chart_days + 230,
    )
    raw_df = history_frame.copy() if history_frame is not None else technical.load_ohlcv(symbol=symbol, days=history_days)
    if history_frame is None:
        from services.price_history_refresh import ingest_history
        ingest_history(symbol,raw_df)
    indicator_df = technical.compute_indicators(raw_df)
    signals = technical.detect_signals(indicator_df)
    latest = indicator_df.iloc[-1]

    ema50 = _safe_float(latest.get("ema50"))
    ema200 = _safe_float(latest.get("ema200"))
    if ema50 is not None and ema200 is not None:
        trend = "TĂNG" if ema50 > ema200 else "GIẢM" if ema50 < ema200 else "SIDEWAY"
    else:
        trend = "SIDEWAY"

    summary = {
        "symbol": symbol,
        "market_source": raw_df.attrs.get("provider"),
        "price_unit": raw_df.attrs.get("price_unit", "thousand_vnd"),
        "volume_unit": "shares",
        "days": history_days,
        "last_price": _round_or_none(latest.get("close")),
        "last_date": _format_date(latest.get("date")),
        "indicators": {
            "rsi": _round_or_none(latest.get("rsi")),
            "macd": _round_or_none(latest.get("macd")),
            "macd_signal": _round_or_none(latest.get("macd_signal")),
            "macd_hist": _round_or_none(latest.get("macd_hist")),
            "bb_upper": _round_or_none(latest.get("bb_upper")),
            "bb_mid": _round_or_none(latest.get("bb_mid")),
            "bb_lower": _round_or_none(latest.get("bb_lower")),
            "ema20": _round_or_none(latest.get("ema20")),
            "ema50": _round_or_none(latest.get("ema50")),
            "ema200": _round_or_none(latest.get("ema200")),
            "volume_ma20": _round_or_none(latest.get("volume_ma20")),
        },
        "signals": signals,
        "trend": trend,
        "generated_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
    }

    # Display-only one-session return. Keep EMA trend and all scoring inputs intact.
    from services.session_price_change import session_price_change
    summary["session_change"] = session_price_change(
        raw_df, symbol=symbol, price_unit=summary["price_unit"],
        latest_date=summary["last_date"], source=summary["market_source"],
    )

    chart_cols = ["date", "open", "high", "low", "close", "volume", "rsi", "macd", "ema20", "ema50"]
    chart_df = indicator_df[chart_cols].dropna(subset=["date","open","high","low","close","volume"]).tail(chart_days).copy()
    chart_df["date"] = chart_df["date"].apply(_format_date)
    chart = chart_df.astype(object).where(pd.notna(chart_df), None).to_dict(orient="records")
    return summary, chart


def get_analysis_bundle(symbol: str, chart_days: int = 90, *, technical_bundle=None) -> Dict[str, Any]:
    """Return on-demand analysis for any valid ticker.

    Scores are computed from the current symbol's fresh technical/fundamental data,
    not looked up from the latest batch screening file. This means a symbol does not
    have to be part of the last `batch_collect.py --symbols ...` run to get Final,
    Valuation, Technical and Risk scores on the Analysis page.
    """
    symbol = str(symbol).strip().upper()
    errors: Dict[str, str] = {}
    error_codes = {}

    technical_data: Dict[str, Any] | None = None
    chart: List[Dict[str, Any]] = []
    try:
        technical_data, chart = technical_bundle if technical_bundle is not None else build_technical_bundle(symbol, chart_days=chart_days)
    except Exception as exc:
        errors["technical"] = str(exc) if getattr(exc,"code",None) else "Không tải hoặc xử lý được dữ liệu kỹ thuật."
        error_codes["technical"] = getattr(exc,"code","technical_unavailable")

    fundamental_data: Dict[str, Any] | None = None
    try:
        fundamental_data = _fundamental_summary(symbol)
        if fundamental_data is not None and not fundamental_data.get("ratios"):
            source = os.getenv("FUNDAMENTAL_DATA_SOURCE", "").strip()
            errors["fundamental"] = (
                "Chưa cấu hình nguồn dữ liệu tài chính (FUNDAMENTAL_DATA_SOURCE). Dữ liệu giá vẫn hoạt động độc lập; chưa thể chấm điểm cơ bản và định giá."
                if not source else
                "Nguồn dữ liệu tài chính chưa trả bảng tỷ số hợp lệ. Kiểm tra quyền truy cập và cấu hình nguồn; chưa thể kết luận chất lượng doanh nghiệp từ dữ liệu thiếu."
            )
    except Exception as exc:
        errors["fundamental"] = f"{type(exc).__name__}: {exc}"

    # Add sector-specific bank metrics without changing generic scoring yet.
    if fundamental_data is not None:
        try:
            from services.symbol_validation_service import validate_analysis_symbol

            symbol_meta = validate_analysis_symbol(symbol)
            if symbol_meta.get("valid") and symbol_meta.get("is_bank"):
                from services.bank_financial_metrics import get_bank_financial_metrics

                fundamental_data["bank_metrics"] = get_bank_financial_metrics(symbol)

                # Bank income uses TOI/NII/PBT/PAT semantics, not regular-company net sales.
                try:
                    from services.bank_income_statement import get_bank_income_statement

                    fundamental_data["bank_income"] = get_bank_income_statement(symbol, periods=4)
                except Exception as exc:
                    fundamental_data["bank_income"] = []
                    errors["bank_income"] = f"{type(exc).__name__}: {exc}"

                # Bank balance uses banking asset/funding semantics, not generic company debt/liquidity.
                try:
                    from services.bank_balance_sheet import get_bank_balance_sheet

                    fundamental_data["bank_balance"] = get_bank_balance_sheet(symbol, periods=4)
                except Exception as exc:
                    fundamental_data["bank_balance"] = []
                    errors["bank_balance"] = f"{type(exc).__name__}: {exc}"

                # Bank cash flow uses explicit/reconciled banking semantics; no conventional FCF.
                try:
                    from services.bank_cash_flow import get_bank_cash_flow

                    fundamental_data["bank_cash_flow"] = get_bank_cash_flow(symbol, periods=4)
                except Exception as exc:
                    fundamental_data["bank_cash_flow"] = []
                    errors["bank_cash_flow"] = f"{type(exc).__name__}: {exc}"
        except Exception as exc:
            errors["bank_metrics"] = f"{type(exc).__name__}: {exc}"

    from flask import has_request_context, g
    if has_request_context() and getattr(g,"financial_errors",None):
        failures=g.financial_errors
        errors["fundamental"] = "; ".join(f"{x['table']} ({x['period']}): {'nguồn giới hạn lượt gọi' if x['reason']=='RateLimitError' else x['reason']}" for x in failures)
        if fundamental_data is not None:fundamental_data["data_errors"]=failures

    scoring: Dict[str, Any] | None = None
    try:
        scoring = _score_stock(symbol, technical_data, fundamental_data)
    except Exception as exc:
        errors["scoring"] = f"{type(exc).__name__}: {exc}"

    monitor: Dict[str, Any] | None = None
    try:
        from monitoring.five_day_analyzer import analyze_symbol
        from recommendation.engine import recommend

        monitor = analyze_symbol(symbol, sessions=5)
        if monitor.get("success") and monitor.get("final_score") is not None and monitor.get("scoring_trade_date")==monitor.get("end_date"):
            monitor = recommend(monitor)
    except Exception as exc:
        errors["monitor"] = f"{type(exc).__name__}: {exc}"

    # Display-only quarterly valuation data is attached AFTER scoring.
    # The annual ratios contract and all scorer inputs remain unchanged.
    if fundamental_data is not None:
        try:
            from fundamental import get_quarterly_valuation_ratios
            fundamental_data["quarterly_valuation_ratios"] = get_quarterly_valuation_ratios(symbol)
            from services.quarterly_display_valuation import calculate_quarterly_valuation
            from services.valuation_statement_inputs import collect_valuation_inputs
            records = collect_valuation_inputs(symbol)
            fundamental_data["quarterly_valuation_status"] = getattr(records,"source_status",{})
            ratios_for_display = fundamental_data["quarterly_valuation_ratios"]
            known = {r["period"] for r in ratios_for_display}
            ratios_for_display.extend({"period":r["period"],"source":r.get("source_label"),"pe":None,"pb":None,"eps":None} for r in records if r["period"] not in known)
            ratios_for_display.sort(key=lambda r:r["period"], reverse=True)
            latest_period = max((r["period"] for r in records), default=None)
            for ratio in ratios_for_display:
                display = calculate_quarterly_valuation(symbol, ratio["period"], latest_period, technical_data, chart, records)
                ratio["eps_ttm"] = display["eps_ttm"]
                ratio["display_valuation"] = display
        except Exception:
            fundamental_data["quarterly_valuation_ratios"] = []

    return {
        "success": technical_data is not None or fundamental_data is not None,
        "symbol": symbol,
        "technical": technical_data,
        "fundamental": fundamental_data,
        "scoring": scoring,
        "chart": chart,
        "monitor": monitor,
        "errors": errors,
        "error_codes": error_codes,
    }


def analysis_bundle_to_snapshot(bundle: Dict[str, Any]) -> Dict[str, Any] | None:
    """Convert an on-demand Analysis bundle into a persistable daily snapshot.

    This lets a symbol added to Watchlist immediately show its latest close and
    component scores without waiting for the scheduled EOD monitor.
    """
    if not isinstance(bundle, dict):
        return None
    symbol = str(bundle.get("symbol") or "").upper().strip()
    technical = bundle.get("technical") or {}
    scoring = bundle.get("scoring") or {}
    chart = bundle.get("chart") or []
    if not symbol or not technical:
        return None

    latest_bar = chart[-1] if isinstance(chart, list) and chart else {}
    indicators = technical.get("indicators") or {}
    components = scoring.get("components") or {}

    def component_score(name: str):
        value = components.get(name) or {}
        return _safe_float(value.get("score") if isinstance(value, dict) else None)

    trade_date = str(technical.get("last_date") or latest_bar.get("date") or "")[:10]
    if not trade_date:
        return None

    return {
        "symbol": symbol,
        "trade_date": trade_date,
        "open": _safe_float(latest_bar.get("open")),
        "high": _safe_float(latest_bar.get("high")),
        "low": _safe_float(latest_bar.get("low")),
        "close": _safe_float(technical.get("last_price") if technical.get("last_price") is not None else latest_bar.get("close")),
        "volume": _safe_float(latest_bar.get("volume")),
        "rsi": _safe_float(indicators.get("rsi")),
        "macd": _safe_float(indicators.get("macd")),
        "macd_signal": _safe_float(indicators.get("macd_signal")),
        "ema20": _safe_float(indicators.get("ema20")),
        "ema50": _safe_float(indicators.get("ema50")),
        "ema200": _safe_float(indicators.get("ema200")),
        "technical_score": component_score("technical"),
        "fundamental_score": component_score("fundamental"),
        "valuation_score": component_score("valuation"),
        "risk_score": component_score("risk"),
        "final_score": _safe_float(scoring.get("final_score")),
        "is_benchmark": 0,
        "captured_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
    }
