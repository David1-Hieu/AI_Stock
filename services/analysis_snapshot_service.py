"""Persist only actual successful analyses, never fabricate historical scores."""
from datetime import datetime
import pandas as pd
from database import upsert_analysis_snapshot_v2,save_recommendation,get_analysis_revisions
from monitoring.five_day_analyzer import analyze_symbol
from recommendation.engine import recommend
from services.session_history import closed_rows,vn_now
from services.price_history_refresh import ingest_history

def stored_signal(symbol, *, analysis_date=None, origin=None):
    analysis=analyze_symbol(symbol,sessions=5,analysis_date=analysis_date)
    if analysis.get("success") and analysis.get("final_score") is not None and analysis.get("scoring_trade_date")==analysis.get("end_date"):
        if origin:analysis["calculation_origin"]=origin
        signal=recommend(analysis)
        signal["analyzed_at"]=vn_now().isoformat()
        signal["scoring_analyzed_at"]=analysis.get("analyzed_at")
        signal["signal_status"]="complete"
        signal["signal_source"]="recommendations.payload_json.system_action"
        saved=save_recommendation(signal)
        signal["signal_created_at"]=saved.get("created_at")
        return signal
    return analysis

def persist_analysis_bundle(bundle, *, refresh_benchmarks=True):
    from services.analysis_service import analysis_bundle_to_snapshot
    technical=bundle.get("technical") or {};scoring=bundle.get("scoring") or {}
    symbol=bundle.get("symbol");chart=bundle.get("chart") or []
    if not symbol or not technical or not chart:return {"saved":False,"reason":"missing_price_data"}
    frame=pd.DataFrame(chart);frame.attrs.update(provider=technical.get("market_source") or "analysis_page",price_unit=technical.get("price_unit"))
    if technical.get("session_change",{}).get("bar_final") is True:frame.attrs["closed_dates"]=[technical.get("last_date")]
    ingest_history(symbol,frame)
    bundle["monitor"]=analyze_symbol(symbol,sessions=5,analysis_date=technical.get("last_date"))
    if not closed_rows([{"trade_date":technical.get("last_date"),"close":technical.get("last_price"),"session_status":"provider_closed" if technical.get("session_change",{}).get("bar_final") is True else None}]):
        return {"saved":False,"reason":"latest_bar_not_confirmed_closed","message":"Nến hôm nay chưa được nguồn xác nhận chốt; chưa lưu điểm cuối phiên"}
    if not bundle.get("success") or scoring.get("final_score") is None or (bundle.get("errors") or {}).get("scoring"):
        return {"saved":False,"reason":"analysis_score_unavailable"}
    failures={k:v for k,v in (bundle.get("errors") or {}).items() if k in {"technical","fundamental","scoring","bank_metrics","bank_income","bank_balance","bank_cash_flow"}}
    if failures:return {"saved":False,"reason":"analysis_incomplete","message":"Phân tích còn lỗi nguồn; giữ điểm và tín hiệu đã lưu trước đó","errors":failures}
    snapshot=analysis_bundle_to_snapshot(bundle)
    if snapshot is None:return {"saved":False,"reason":"snapshot_unavailable"}
    snapshot.update(grade=scoring.get("grade"),eligible=scoring.get("eligible"),scoring_mode=scoring.get("scoring_mode"),scoring_version=scoring.get("version"),scoring_profile_version=scoring.get("scoring_profile_version"),payload=scoring,source=technical.get("market_source"),price_unit=technical.get("price_unit"),adjustment_basis=frame.attrs.get("adjustment_basis") or "provider_default:"+str(technical.get("market_source")),session_status="provider_closed" if technical.get("session_change",{}).get("bar_final") is True else "historical_daily")
    upsert_analysis_snapshot_v2(snapshot)
    from services.price_history_refresh import refresh_universe
    if refresh_benchmarks:refresh_universe(["VNINDEX","VN30"])
    signal=stored_signal(symbol,analysis_date=snapshot["trade_date"],origin=scoring.get("calculation_origin"))
    bundle["monitor"]=signal
    return {"saved":True,"trade_date":snapshot["trade_date"],"analyzed_at":snapshot["captured_at"],"signal_saved":bool(signal.get("system_action"))}
