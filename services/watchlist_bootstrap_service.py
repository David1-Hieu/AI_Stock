"""Initialize a watch symbol from prices without running financial analysis."""
from services.price_history_refresh import refresh_universe
from monitoring.five_day_analyzer import analyze_symbol

def bootstrap_watchlist_symbol(symbol,*,force=False):
    symbol=str(symbol or "").strip().upper()
    sync=refresh_universe([symbol],force=force)
    analysis=analyze_symbol(symbol,sessions=5)
    return {"success":bool(sync.get(symbol,{}).get("success")),"symbol":symbol,"price_sync":sync.get(symbol),"benchmark_sync":{k:sync.get(k) for k in ("VNINDEX","VN30")},"five_day":analysis,"recommendation_saved":False,"error":sync.get(symbol,{}).get("message")}
