"""Price windows from OHLCV; point-in-time scores remain separate and as-of safe."""
from database import get_daily_prices_as_of,get_scoring_snapshot_as_of,get_snapshots,get_technical_snapshots_as_of
from services.session_history import price_window,closed_rows

ANALYZER_VERSION="five-day-v3"
TECHNICAL_VERSION="technical-v1"
DEFAULT_TIMEFRAME="1D"
SUPPORTED_TIMEFRAMES={"1D"}

def analyze_symbol(symbol,sessions=5,*,analysis_date=None,timeframe="1D"):
    symbol=str(symbol or "").strip().upper();sessions=int(sessions)
    if not symbol or sessions<2 or timeframe!="1D":
        return {"success":False,"symbol":symbol,"error":"Mã, số phiên hoặc khung thời gian không hợp lệ","requested_timeframe":timeframe,"supported_timeframes":["1D"]}
    limit=max(60,sessions*4)
    def prices(code):return get_daily_prices_as_of(code,end_date=analysis_date,limit=limit) or get_snapshots(code,limit=limit)
    result=price_window(prices(symbol),{code:prices(code) for code in ("VNINDEX","VN30")},sessions)
    result.update(symbol=symbol,analyzer_version=ANALYZER_VERSION,timeframe=timeframe,alignment_mode="exact_same_endpoint_dates")
    end=result.get("end_date");start=result.get("start_date")
    tech=get_technical_snapshots_as_of(symbol,end_date=end,limit=limit,technical_version=TECHNICAL_VERSION) if end else []
    bydate={str(x["trade_date"])[:10]:x for x in tech};first=bydate.get(start,{}) if start else {};last=bydate.get(end,{})
    # Legacy snapshots are read-only compatibility data, never backfilled scores.
    legacy={str(x["trade_date"])[:10]:x for x in get_snapshots(symbol,limit=limit)}
    first=first or legacy.get(start,{}) or {};last=last or legacy.get(end,{}) or {}
    scoring=(get_scoring_snapshot_as_of(symbol,end_date=end) or legacy.get(end,{}) or {}) if end else {}
    origins={"start":"snapshot" if first.get("technical_score") is not None else None,"end":"snapshot" if last.get("technical_score") is not None else None}
    for label,date,row in (("start",start,first),("end",end,last)):
        if date and row.get("technical_score") is None:
            history=closed_rows(get_daily_prices_as_of(symbol,end_date=date,limit=520))
            if len(history)>=200:
                try:
                    import pandas as pd
                    from services.analysis_service import build_technical_bundle
                    from screening.scoring_engine import score_technical
                    frame=pd.DataFrame(history).rename(columns={"trade_date":"date"})
                    summary,_=build_technical_bundle(symbol,history_frame=frame)
                    if summary.get("last_date")!=date:raise ValueError("wrong endpoint")
                    row.update(technical_score=score_technical(summary)["score"],rsi=summary["indicators"].get("rsi"),macd=summary["indicators"].get("macd"),macd_signal=summary["indicators"].get("macd_signal"))
                    origins[label]="recomputed_ohlcv"
                except (ValueError,KeyError,TypeError) as exc:result["missing"]["technical_"+label]="Không tính được điểm kỹ thuật phiên "+date+" ("+type(exc).__name__+")"
            else:result["missing"]["technical_"+label]="Thiếu lịch sử chỉ báo tại "+date+": có "+str(len(history))+" phiên; cần ít nhất 200 phiên cho EMA200"
    result["technical_score_origins"]=origins
    a=first.get("technical_score");b=last.get("technical_score")
    result.update(technical_score_start=a,technical_score_end=b,technical_score_change=b-a if a is not None and b is not None else None,rsi_start=first.get("rsi"),rsi_end=last.get("rsi"),macd_end=last.get("macd"),macd_signal_end=last.get("macd_signal"),technical_version=TECHNICAL_VERSION,technical_start_available=bool(first),technical_end_available=bool(last),final_score=scoring.get("final_score"),grade=scoring.get("grade"),scoring_mode=scoring.get("scoring_mode"),scoring_profile_version=scoring.get("scoring_profile_version"),scoring_trade_date=scoring.get("trade_date"),analyzed_at=scoring.get("captured_at"),scoring_as_of_safe=not scoring.get("trade_date") or scoring["trade_date"]<=end)
    result["score_current"]=result["final_score"] is not None and result.get("scoring_trade_date")==end
    if result["final_score"] is None:result["missing"]["final_score"]="Chưa có kết quả phân tích được lưu; cập nhật giá không tự tạo điểm"
    elif not result["score_current"]:result["missing"]["final_score"]="Điểm ghi nhận từ phiên %s; chưa có phân tích cho phiên giá %s"%(result.get("scoring_trade_date"),end)
    from database import _db
    import json
    with _db() as conn:
        record=conn.execute("SELECT * FROM recommendations WHERE symbol=? AND analysis_date=? AND window_sessions=? ORDER BY id DESC LIMIT 1",(symbol,end,sessions)).fetchone()
    result["signal_status"]="not_run"
    if record:
        record=dict(record)
        try:payload=json.loads(record.get("payload_json") or "{}")
        except (ValueError,TypeError):payload={}
        if payload.get("symbol")==symbol and payload.get("analysis_date")==end:
            result["system_action"]=payload.get("system_action")
            if payload.get("success") and not result["system_action"] and payload.get("signals")==[]:result["signal_status"]="no_trigger"
            result["signal_status"]=("complete" if result.get("system_action") else "no_trigger" if payload.get("signals")==[] else "incomplete") if payload.get("success") else "incomplete"
            result["signal_created_at"]=record.get("created_at")
            result["signal_source"]="recommendations.payload_json.system_action"
    return result
