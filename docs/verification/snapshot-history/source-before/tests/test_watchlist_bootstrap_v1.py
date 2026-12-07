from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main():
    import services.watchlist_bootstrap_service as svc

    originals = {
        name: getattr(svc, name)
        for name in (
            "ensure_price_history",
            "build_symbol_snapshots",
            "get_latest_scoring_snapshot",
            "analyze_symbol",
            "recommend",
            "save_recommendation",
        )
    }
    saved = []

    try:
        svc.ensure_price_history = lambda symbol, required_rows: {
            "symbol": symbol, "required_rows": required_rows,
            "stored_rows": 520, "latest_date": "2026-09-08",
            "latest_close": 249.6, "full_fetch": True, "source": "fake",
        }
        svc.build_symbol_snapshots = lambda symbol, **kwargs: {
            "symbol": symbol, "price_rows": 520,
            "valid_indicator_rows": 321, "rows_saved": 10,
            "first_date": "2026-08-26", "last_date": "2026-09-08",
            "technical_version": "technical-v1",
        }
        svc.get_latest_scoring_snapshot = lambda symbol: {
            "symbol": symbol, "trade_date": "2026-09-08", "final_score": 47.15
        }
        svc.analyze_symbol = lambda symbol, sessions=5: {
            "success": True, "symbol": symbol,
            "analysis_date": "2026-09-08", "end_date": "2026-09-08",
            "window_sessions": 5, "average_close_5d": 240.0,
            "return_5d": 2.0, "relative_strength_vnindex": 1.5,
            "relative_strength_vn30": 1.2, "technical_score_change": 5.0,
            "rsi_end": 55.0, "macd_end": 1.0, "macd_signal_end": 0.8,
            "max_drawdown_5d": -1.0, "final_score": 47.15,
            "scoring_as_of_safe": True,
        }
        svc.recommend = lambda a: {
            **a, "recommendation_version": "recommendation-v2",
            "quality_band": "WEAK", "tactical_state": "CONSTRUCTIVE",
            "system_action": "WATCH", "confidence": "MEDIUM",
        }
        svc.save_recommendation = lambda payload: saved.append(payload) or payload

        result = svc.bootstrap_watchlist_symbol("vic")

        assert result["success"] is True
        assert result["symbol"] == "VIC"
        assert result["price_sync"]["stored_rows"] == 520
        assert result["technical_sync"]["rows_saved"] == 10
        assert result["five_day"]["average_close_5d"] == 240.0
        assert result["five_day"]["relative_strength_vnindex"] == 1.5
        assert result["recommendation"]["system_action"] == "WATCH"
        assert result["recommendation_saved"] is True
        assert len(saved) == 1

        print("PASS | watchlist bootstrap v1")
        print("VIC -> price 520 | technical 10 | 5D/RS/Recommendation ready")
    finally:
        for name, value in originals.items():
            setattr(svc, name, value)


if __name__ == "__main__":
    main()
