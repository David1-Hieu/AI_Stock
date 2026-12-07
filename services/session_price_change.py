"""Display-only change between distinct daily trading bars; independent of TA trend."""
from decimal import Decimal, InvalidOperation
import pandas as pd


def _session_date(value):
    try:
        stamp=pd.Timestamp(value)
        if pd.isna(stamp):return None
        stamp=stamp.tz_localize("Asia/Ho_Chi_Minh") if stamp.tzinfo is None else stamp.tz_convert("Asia/Ho_Chi_Minh")
        return stamp
    except (ValueError,TypeError,OverflowError):return None


def session_price_change(history, *, symbol, price_unit, latest_date=None, source=None):
    """Use the last two distinct valid sessions, never calendar-day subtraction.

    Values retain the history's price basis/unit. No reference-price, candle-color,
    multi-session performance or EMA value participates in this comparison.
    """
    result={"available":False,"basis":"previous_session_close","symbol":str(symbol).upper(),
            "date":None,"previous_date":None,"close":None,"previous_close":None,
            "delta":None,"delta_pct":None,"delta_vnd":None,"direction":None,
            "price_unit":price_unit,"source":source,"timezone":"Asia/Ho_Chi_Minh",
            "bar_final":None,"reason":"previous_session_missing"}
    if history is None or history.empty or not {"date","close"}.issubset(history.columns):return result
    target=_session_date(latest_date) if latest_date is not None else None
    target_day=target.date() if target is not None else None
    # Keep timestamps to choose the last update of a duplicated day consistently.
    sessions={}
    for position,(_,row) in enumerate(history.iterrows()):
        if "symbol" in history.columns and str(row["symbol"]).upper()!=result["symbol"]:continue
        stamp=_session_date(row["date"])
        if stamp is None:continue
        day=stamp.date()
        if target_day is not None and day>target_day:continue
        try:
            close=Decimal(str(row["close"]))
            if not close.is_finite() or close<=0:continue
        except (InvalidOperation,ValueError,TypeError):continue
        order=(stamp.value,position)
        if day not in sessions or order>sessions[day][0]:sessions[day]=(order,close)
    if not sessions:return result
    days=sorted(sessions)
    current_day=target_day or days[-1]
    if current_day not in sessions:
        result.update(date=current_day.isoformat(),reason="latest_session_missing");return result
    close=sessions[current_day][1]
    result.update(date=current_day.isoformat(),close=float(close))
    previous=[day for day in days if day<current_day]
    if not previous:return result
    previous_day=previous[-1];previous_close=sessions[previous_day][1]
    delta=close-previous_close;pct=delta/previous_close*Decimal(100)
    result.update(previous_date=previous_day.isoformat(),previous_close=float(previous_close))
    factors={"thousand_vnd":Decimal(1000),"vnd":Decimal(1),"VND":Decimal(1),"point":None}
    if price_unit not in factors:
        result["reason"]="price_unit_unknown";return result
    factor=factors[price_unit]
    result.update(available=True,delta=float(delta),delta_pct=float(pct),
                  delta_vnd=float(delta*factor) if factor is not None else None,
                  direction="up" if delta>0 else "down" if delta<0 else "flat",reason=None)
    return result
