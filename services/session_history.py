"""Closed daily sessions and independent price-only rolling indicators."""
from datetime import datetime,date as calendar_date
from math import isfinite
from statistics import pstdev
from zoneinfo import ZoneInfo
import pandas as pd

VN=ZoneInfo("Asia/Ho_Chi_Minh")

def vn_now(now=None):
    stamp=pd.Timestamp(now or datetime.now(VN))
    return stamp.tz_localize(VN) if stamp.tzinfo is None else stamp.tz_convert(VN)

def trade_day(value):
    try:
        stamp=pd.Timestamp(value)
        if pd.isna(stamp):return None
        if stamp.tzinfo is not None:stamp=stamp.tz_convert(VN)
        return stamp.date().isoformat()
    except (ValueError,TypeError):return None

def number(value):
    try:
        result=float(value)
        return result if isfinite(result) else None
    except (TypeError,ValueError):return None

def closed_rows(rows,now=None):
    """Conservative EOD policy: historical daily bar or explicit provider close.

    Without a provider final flag today's bar is excluded even after 15:00.
    Historical daily bars are accepted as historical, not advertised as a final
    flag returned by FHSC. Weekends are not manufactured into trading sessions.
    """
    from services.trading_calendar import read_calendar,trading_day
    calendar=read_calendar()
    today=vn_now(now).date().isoformat();dedup={};orders={}
    for position,raw in enumerate(rows):
        row=dict(raw);date=trade_day(row.get("trade_date") or row.get("date"));close=number(row.get("close"))
        if not date or close is None or close<=0 or date>today:continue
        # Filter known holidays on read too: legacy SQLite rows may predate the calendar.
        # Unknown calendar coverage does not invent a closure for historical source bars.
        if trading_day(calendar_date.fromisoformat(date),calendar) is False:continue
        status=row.get("session_status")
        if date==today and status!="provider_closed":continue
        row.update(trade_date=date,close=close)
        row["session_status"]=status or "historical_daily"
        stamp=pd.Timestamp(raw.get("date") or raw.get("trade_date"))
        order=(stamp.value,position)
        if date not in orders or order>orders[date]:dedup[date]=row;orders[date]=order
    return [dedup[d] for d in sorted(dedup)]

def basis(row):
    # Unknown adjustment status is kept source-specific; never mix brokers.
    source=str(row.get("source") or "legacy")
    unit=row.get("price_unit") or ("thousand_vnd" if "vnstock" in source or source=="analysis_page" else "legacy_unspecified")
    return unit,row.get("adjustment_basis") or source

def coherent(rows):return len({basis(row) for row in rows})<=1

def price_window(stock_rows,benchmarks=None,sessions=5,now=None):
    rows=closed_rows(stock_rows,now);n=int(sessions);window=rows[-(n+1):];last=rows[-1] if rows else {};missing={}
    average=None;change=None;start=None
    if len(rows)>=n and coherent(rows[-n:]):average=sum(x["close"] for x in rows[-n:])/n
    else:missing["average_close_5d"]="Cần %d giá đóng cửa cùng cơ sở; hiện có %d"%(n,min(len(rows),n))
    if len(window)==n+1 and coherent(window):
        start=window[0]["trade_date"];change=(window[-1]["close"]/window[0]["close"]-1)*100
    else:missing["return_5d"]="Cần %d giá đóng cửa cùng cơ sở cho %d khoảng thay đổi; hiện có %d"%(n+1,n,len(window))
    out={"success":change is not None,"required_sessions":n,"required_price_points":n+1,"available_price_points":len(rows),"window_sessions":n,"window_price_points":len(window),"return_interval_count":n if change is not None else None,"return_definition":"close_t_div_close_t_minus_5_minus_1" if n==5 else "close_t_div_close_t_minus_n_minus_1","start_date":start,"end_date":last.get("trade_date"),"analysis_date":last.get("trade_date"),"aligned_dates":[x["trade_date"] for x in window],"average_dates":[x["trade_date"] for x in rows[-n:]],"start_close":window[0]["close"] if start else None,"end_close":last.get("close"),"average_close_5d":average,"avg_close_5d":average,"return_5d":change,"price_unit":last.get("price_unit"),"price_source":last.get("source"),"adjustment_basis":last.get("adjustment_basis"),"adjustment_status":"unverified" if "provider_default" in str(last.get("adjustment_basis")) else None,"session_status":last.get("session_status"),"missing":missing,"stock_sessions":len(rows)}
    daily=[(b["close"]/a["close"]-1)*100 for a,b in zip(window,window[1:])]
    peak=window[0]["close"] if window else None;drawdown=0
    for row in window:
        peak=max(peak,row["close"]);drawdown=min(drawdown,(row["close"]/peak-1)*100)
    out.update(volatility_5d=pstdev(daily) if change is not None else None,max_drawdown_5d=drawdown if change is not None else None)
    for name in ("VNINDEX","VN30"):
        key=name.lower();br=closed_rows((benchmarks or {}).get(name,[]),now);by_date={x["trade_date"]:x for x in br};br_return=None
        if start and start in by_date and last.get("trade_date") in by_date:
            ends=[by_date[start],by_date[last["trade_date"]]]
            if coherent(ends):br_return=(ends[1]["close"]/ends[0]["close"]-1)*100
        out[key+"_sessions"]=len(br);out[key+"_return_5d"]=br_return
        out["relative_strength_"+key]=change-br_return if change is not None and br_return is not None else None
        if br_return is None:missing["relative_strength_"+key]="Thiếu giá %s cùng cơ sở tại đúng hai ngày %s và %s"%(name,start or "đầu cửa sổ",last.get("trade_date") or "cuối cửa sổ")
    out["available_common_sessions"]=len(set(x["trade_date"] for x in rows)&set(x["trade_date"] for x in closed_rows((benchmarks or {}).get("VNINDEX",[]),now)))
    out["error"]=missing.get("return_5d")
    return out
