from __future__ import annotations

import json
import logging
import sys
from typing import Any, Dict

from database import get_latest_scoring_snapshot, save_recommendation
from monitoring.five_day_analyzer import analyze_symbol
from monitoring.historical_technical_backfill import build_symbol_snapshots
from recommendation.engine import recommend
from services.eod_persistence_service import (
    CANONICAL_TECHNICAL_ROWS,
    TECHNICAL_VERSION,
    ensure_price_history,
)

LOGGER = logging.getLogger(__name__)
RECENT_TECHNICAL_SNAPSHOTS = 10


def bootstrap_watchlist_symbol(symbol: str) -> Dict[str, Any]:
    symbol = str(symbol or "").upper().strip()
    if not symbol:
        return {"success": False, "symbol": symbol, "error": "symbol must not be empty"}

    try:
        price_sync = ensure_price_history(
            symbol,
            required_rows=CANONICAL_TECHNICAL_ROWS,
        )

        technical_sync = build_symbol_snapshots(
            symbol,
            price_history=CANONICAL_TECHNICAL_ROWS,
            snapshot_limit=RECENT_TECHNICAL_SNAPSHOTS,
            technical_version=TECHNICAL_VERSION,
        )

        scoring = get_latest_scoring_snapshot(symbol)
        analysis = analyze_symbol(symbol, sessions=5)

        recommendation = None
        saved = None
        if analysis.get("success") and analysis.get("final_score") is not None:
            recommendation = recommend(analysis)
            if (
                recommendation.get("success")
                and recommendation.get("system_action")
                not in (None, "", "WAIT_FOR_DATA")
            ):
                saved = save_recommendation(recommendation)

        return {
            "success": bool(analysis.get("success")),
            "symbol": symbol,
            "price_sync": price_sync,
            "technical_sync": technical_sync,
            "scoring_available": scoring is not None,
            "scoring_trade_date": (scoring or {}).get("trade_date"),
            "five_day": analysis,
            "recommendation": recommendation,
            "recommendation_saved": saved is not None,
            "error": None if analysis.get("success") else analysis.get("error"),
        }
    except Exception as exc:
        LOGGER.exception("Watchlist bootstrap failed for %s", symbol)
        return {
            "success": False,
            "symbol": symbol,
            "price_sync": None,
            "technical_sync": None,
            "scoring_available": False,
            "five_day": None,
            "recommendation": None,
            "recommendation_saved": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python -m services.watchlist_bootstrap_service VIC")
        return 2
    result = bootstrap_watchlist_symbol(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
