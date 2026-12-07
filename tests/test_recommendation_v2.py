from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from recommendation.engine import recommend


def main():
    strong_positive = {
        "success": True,
        "symbol": "ACB",
        "return_5d": 4.0,
        "relative_strength_vnindex": 3.0,
        "relative_strength_vn30": 2.5,
        "technical_score_change": 7.0,
        "rsi_end": 55.0,
        "macd_end": 1.2,
        "macd_signal_end": 0.9,
        "max_drawdown_5d": -2.0,
        "final_score": 82.0,
    }
    result = recommend(strong_positive)
    assert result["recommendation_version"] == "recommendation-v2"
    assert result["quality_band"] == "STRONG"
    assert result["tactical_state"] == "POSITIVE"
    assert result["system_action"] == "ACCUMULATE_ON_PULLBACK"
    assert result["rule_score"] == result["tactical_score"]
    assert result["evidence_count"] == 8

    weak_negative = {
        "success": True,
        "symbol": "TEST",
        "return_5d": -5.0,
        "relative_strength_vnindex": -3.0,
        "relative_strength_vn30": -3.0,
        "technical_score_change": -8.0,
        "rsi_end": 30.0,
        "macd_end": -1.0,
        "macd_signal_end": 0.0,
        "max_drawdown_5d": -7.0,
        "final_score": 45.0,
    }
    result2 = recommend(weak_negative)
    assert result2["quality_band"] == "WEAK"
    assert result2["tactical_state"] == "NEGATIVE"
    assert result2["system_action"] == "REDUCE_OR_EXIT_REVIEW"

    no_data = recommend({"success": False, "symbol": "TEST"})
    assert no_data["system_action"] == "WAIT_FOR_DATA"

    print("PASS | recommendation-v2")
    print("strong_positive =", result["system_action"], result["quality_band"], result["tactical_state"])
    print("weak_negative =", result2["system_action"], result2["quality_band"], result2["tactical_state"])


if __name__ == "__main__":
    main()
