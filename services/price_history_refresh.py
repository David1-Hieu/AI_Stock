"""Small, serialized OHLCV refreshes; no financial statements or sentiment imports."""
import json,logging,os,threading
from datetime import datetime
from database import (get_daily_prices,get_db_path,get_price_refresh_state,save_price_refresh_state,upsert_daily_price)
from services.market_data_service import get_market_data_service
from services.session_history import closed_rows,trade_day,vn_now,number

_LOCK=threading.RLock()
LOGGER=logging.getLogger(__name__)

def ingest_history(symbol,frame,now=None):
    source=frame.attrs.get("provider") or "unknown"
    unit=frame.attrs.get("price_unit")
    if unit not in {"thousand_vnd","point","vnd","VND"}:raise ValueError("OHLCV price unit is not verified")
    rows=[];closed=set(frame.attrs.get("closed_dates") or [])
    for raw in frame.to_dict(orient="records"):
        day=trade_day(raw.get("date") or raw.get("time"));flag=raw.get("is_final",raw.get("is_closed"))
        rows.append({**raw,"symbol":symbol,"trade_date":day,"source":source,"price_unit":unit,"adjustment_basis":frame.attrs.get("adjustment_basis") or "provider_default:"+source,"session_status":"provider_closed" if flag is True or day in closed else None})
    accepted=closed_rows(rows,now)
    saved=[]
    for row in accepted:
        # Store a complete usable bar; malformed rows must not overwrite good data.
        values=[number(row.get(k)) for k in ("open","high","low","close","volume")]
        if any(x is None for x in values):continue
        o,h,l,c,v=values
        if l<=0 or v<0 or l>min(o,c) or h<max(o,c):continue
        upsert_daily_price(row)
        saved.append(row)
    return saved

def refresh_symbol(symbol,*,force=False,market_service=None,now=None):
    symbol=str(symbol).strip().upper();stamp=vn_now(now);iso=stamp.isoformat()
    profile=str(getattr(market_service,"source",None) or os.getenv("MARKET_DATA_SOURCE","dnse"))+":1D:12:v5"
    with _LOCK:
        previous=get_price_refresh_state(symbol);cached=(previous or {}).get("result") or {}
        attempted=(previous or {}).get("attempted_at")
        ttl=max(1,int(os.getenv("PRICE_REFRESH_SECONDS","300"))) if cached.get("success") else 60
        if attempted and not force and cached.get("request_profile")==profile:
            age=(stamp-vn_now(attempted)).total_seconds()
            if 0<=age<ttl and str(attempted)[:10]==iso[:10]:return {**cached,"cache_hit":True}
        try:
            frame=(market_service or get_market_data_service()).get_ohlcv(symbol,days=12,interval="1D")
            accepted=ingest_history(symbol,frame,stamp)
            if not accepted:raise ValueError("Nguồn chưa có nến ngày lịch sử hợp lệ; nến hôm nay chưa xác nhận được loại khỏi số cuối phiên")
            result={"success":True,"symbol":symbol,"source":frame.attrs.get("provider"),"closed_through":accepted[-1]["trade_date"],"accepted_rows":len(accepted),"excluded_rows":len(frame)-len(accepted),"fetched_at":iso,"cache_hit":False,"close_policy":"historical_daily_or_provider_closed; unconfirmed_today_excluded","adjustment_status":"unverified_provider_default"}
            result["request_profile"]=profile
            save_price_refresh_state(symbol,result,iso,iso)
        except Exception as exc:
            # Do not serialize provider exception strings or signed credentials.
            LOGGER.warning("Price refresh failed symbol=%s type=%s",symbol,type(exc).__name__)
            result={"success":False,"symbol":symbol,"reason":getattr(exc,"code","price_source_unavailable"),"upstream_status":getattr(exc,"upstream_status",None),"error_type":type(exc).__name__,"message":str(exc) if getattr(exc,"code",None) else "Chưa cập nhật được giá từ nguồn; dữ liệu đã lưu vẫn được giữ", "attempted_at":iso,"last_success_at":(previous or {}).get("succeeded_at"),"cache_hit":False}
            result["request_profile"]=profile
            save_price_refresh_state(symbol,result,iso)
        return result

def refresh_universe(symbols,*,force=False,market_service=None,now=None):
    codes=list(dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip()))
    if not codes:return {}
    result={}
    for code in list(dict.fromkeys(["VNINDEX","VN30"]+codes)):
        result[code]=refresh_symbol(code,force=force,market_service=market_service,now=now)
    return result
