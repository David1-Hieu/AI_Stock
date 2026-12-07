"""Legacy command entry now verifies price-only bootstrap."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch

def main():
    import services.watchlist_bootstrap_service as svc
    with patch.object(svc,"refresh_universe",return_value={"VIC":{"success":True},"VNINDEX":{"success":True},"VN30":{"success":True}}) as refresh,patch.object(svc,"analyze_symbol",return_value={"success":True,"average_close_5d":240,"return_5d":2,"final_score":None}):
        result=svc.bootstrap_watchlist_symbol("vic")
    refresh.assert_called_once_with(["VIC"],force=False)
    assert result["success"] and result["five_day"]["average_close_5d"]==240
    assert result["recommendation_saved"] is False
    print("PASS | price-only watchlist bootstrap; no financial scoring/history fabrication")

if __name__=="__main__":main()
