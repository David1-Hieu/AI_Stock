"""Canonical Database v2 end-of-day runner.

Post-Phase-5 cleanup:
- Database v2 persistence is the only EOD market-data write path.
- Legacy daily_snapshots are no longer written by run_eod.
- Five-Day Analyzer v2 reads DB v2 and Recommendation v2 is saved after persistence.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from database import get_watchlist, save_recommendation
from monitoring.five_day_analyzer import analyze_symbol
from recommendation.engine import recommend
from services.eod_persistence_service import persist_eod_universe

LOGGER = logging.getLogger("run_eod")
BENCHMARKS = ("VNINDEX", "VN30")


def run_once() -> Dict[str, Any]:
    watchlist = [
        item["symbol"]
        for item in get_watchlist()
        if item.get("status") == "ACTIVE"
    ]
    errors: List[Dict[str, str]] = []

    v2_persistence = persist_eod_universe(
        watchlist,
        benchmarks=BENCHMARKS,
    )

    for item in v2_persistence.get("errors", []):
        errors.append(
            {
                "symbol": str(item.get("symbol") or ""),
                "error": f"Database v2 EOD: {item.get('error')}",
            }
        )

    persisted_symbols = {
        str(item.get("symbol") or "").upper().strip()
        for item in v2_persistence.get("stocks", [])
        if item.get("success")
    }

    recommendations: List[Dict[str, Any]] = []
    for symbol in watchlist:
        if symbol not in persisted_symbols:
            # Do not create a fresh recommendation from stale state when this
            # symbol failed the current EOD persistence run.
            continue
        try:
            analysis = analyze_symbol(symbol, sessions=5)
            recommendation = recommend(analysis)
            recommendations.append(recommendation)
            if recommendation.get("success"):
                save_recommendation(recommendation)
        except Exception as exc:
            LOGGER.exception("Recommendation EOD failed for %s", symbol)
            errors.append(
                {
                    "symbol": symbol,
                    "error": f"Recommendation: {type(exc).__name__}: {exc}",
                }
            )

    return {
        "success": bool(v2_persistence.get("success")) and len(errors) == 0,
        "watchlist_count": len(watchlist),
        # Keep response keys for existing frontend/API clients.
        "captured_count": 0,
        "captures": [],
        "legacy_capture_disabled": True,
        "v2_persistence": v2_persistence,
        "recommendations": recommendations,
        "errors": errors,
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    print(json.dumps(run_once(), ensure_ascii=False, indent=2, default=str))
