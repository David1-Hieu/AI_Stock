"""Vnstock 6 fundamental gateway; no legacy broker scraping fallback."""
from services.source_diagnostics import upstream_status, source_service_notice, service_notice_message
import os
import logging
from functools import lru_cache
import pandas as pd
logger = logging.getLogger(__name__)

class VnstockDataFundamentalService:
    METHOD_MAP = {"ratio":"ratio", "income":"income_statement", "balance":"balance_sheet", "cash_flow":"cash_flow"}
    def load_table(self, symbol, table_type, period, lang="vi"):
        if table_type not in self.METHOD_MAP: raise ValueError("Loại báo cáo không hợp lệ")
        source = os.getenv("FUNDAMENTAL_DATA_SOURCE", "").strip().lower()
        if not source:
            logger.info("Fundamental provider not configured")
            return pd.DataFrame()
        from flask import has_request_context, g
        cache = None
        cache_key = (source, symbol.upper(), table_type, period, lang)
        if has_request_context():
            if not hasattr(g, "financial_tables"):
                g.financial_tables = {}
            cache = g.financial_tables
            if cache_key in cache:
                result = cache[cache_key].copy()
                result.attrs["fetch"] = dict(result.attrs.get("fetch", {}), origin="request_cache")
                return result
        from vnstock import Fundamental
        try:
            method = getattr(Fundamental(source).equity(symbol), self.METHOD_MAP[table_type])
            frame = method(period=period) if table_type == "ratio" else method(period=period, lang=lang, format="wide")
            if not isinstance(frame,pd.DataFrame): raise ValueError("Invalid financial frame")
            if table_type != "ratio":
                from services.financial_statement_ids import normalize_statement_ids
                frame = normalize_statement_ids(frame)
            frame.attrs["provider"] = "vnstock6:"+source
            frame.attrs["fetch"] = {"status":"success", "origin":"direct_api", "table":table_type, "period":period}
            if cache is not None:
                cache[cache_key] = frame.copy()
            return frame
        except Exception as exc:
            if has_request_context():
                if not hasattr(g,"financial_errors"):g.financial_errors=[]
                g.financial_errors.append({"symbol":symbol,"table":table_type,"period":period,"reason":type(exc).__name__,"code":str(getattr(exc,"code","")),"http_status":upstream_status(exc),"source_notice":source_service_notice(exc)})
            logger.warning("Fundamental unavailable id=%s symbol=%s table=%s period=%s error=%s upstream_status=%s",getattr(g,"request_id",None) if has_request_context() else None,symbol,table_type,period,type(exc).__name__,upstream_status(exc))
            frame = pd.DataFrame()
            frame.attrs["provider"] = "vnstock6:"+source
            frame.attrs["fetch"] = {"status":"source_error", "origin":"direct_api", "table":table_type, "period":period,
                                    "error_type":type(exc).__name__, "http_status":upstream_status(exc), "source_notice":source_service_notice(exc)}
            return frame

@lru_cache(maxsize=1)
def get_fundamental_data_service(): return VnstockDataFundamentalService()
def load_finance_table(symbol, table_type, period, lang="vi"):
    return get_fundamental_data_service().load_table(symbol,table_type,period,lang)
