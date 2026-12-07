from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from screening.scoring_engine import load_config, score_stock


def technical_sample():
    return {
        "last_price": 60.0,
        "trend": "SIDEWAY",
        "indicators": {
            "rsi": 52.0, "macd": 0.2, "macd_signal": 0.1, "macd_hist": 0.1,
            "ema20": 59.0, "ema50": 58.0, "ema200": 57.0,
            "bb_upper": 62.0, "bb_mid": 60.0, "bb_lower": 58.0,
        },
        "signals": {},
    }


def bank_fundamental():
    return {
        "ratios": [{"pe": 12.0, "pb": 2.0, "roe": 16.0, "roa": 1.5, "eps": 5000}],
        "income": [{"net_income": 1000}],
        "balance": {"total_debt": 9000, "total_assets": 10000, "cash": 1000},
        "bank_metrics": {
            "available": True, "roe": 16.0, "roa": 1.5, "nim": 0.65,
            "cir": 38.0, "ldr": 80.0, "nii_growth": 12.0,
            "credit_growth": 14.0, "deposit_growth": 11.0,
            "profit_growth": 15.0, "provision_growth": 8.0,
        },
    }


def generic_fundamental():
    return {
        "ratios": [{"pe": 15.0, "pb": 3.0, "roe": 20.0, "roa": 10.0, "eps": 5000, "net_margin": 20.0, "debt_equity": 1.0}],
        "income": [{"net_income": 1000, "revenue_growth_yoy": 10.0, "profit_growth_yoy": 10.0}],
        "balance": {"total_debt": 5000, "total_assets": 10000, "cash": 1000},
    }


def main():
    cfg = load_config()
    assert "bank_scoring" in cfg

    bank_result = score_stock("VCB", technical_sample(), bank_fundamental())
    assert bank_result["scoring_mode"] == "BANK"
    assert bank_result["components"]["fundamental"]["mode"] == "BANK"
    assert bank_result["components"]["risk"]["mode"] == "BANK"
    assert "nim" in bank_result["components"]["fundamental"]["breakdown"]
    assert "debt_assets" not in bank_result["components"]["risk"]["metrics"]

    generic_result = score_stock("FPT", technical_sample(), generic_fundamental())
    assert generic_result["scoring_mode"] == "GENERIC"
    assert "mode" not in generic_result["components"]["fundamental"]
    assert "debt_assets" in generic_result["components"]["risk"]["metrics"]

    print("PASS | config-driven bank scoring")
    print("BANK final =", bank_result["final_score"])
    print("GENERIC final =", generic_result["final_score"])


if __name__ == "__main__":
    main()
