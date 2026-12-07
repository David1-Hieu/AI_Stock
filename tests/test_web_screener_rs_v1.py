from __future__ import annotations

import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _fake_row(symbol: str):
    scores = {"FPT": 63.39, "MBB": 80.47, "HPG": 64.30}
    return {
        "symbol": symbol,
        "final_score": scores[symbol],
        "screening_score": scores[symbol],
        "fundamental_score": 60.0,
        "valuation_score": 70.0,
        "technical_score": 50.0,
        "risk_score": 80.0,
        "grade": "B",
        "eligible": True,
        "error": None,
    }


def main():
    import services.screener_service as svc

    originals = {
        "collect_one_symbol": svc.collect_one_symbol,
        "calculate_relative_strength_many": svc.calculate_relative_strength_many,
        "WEB_RESULT_PATH": svc.WEB_RESULT_PATH,
        "BATCH_RESULTS_DIR": svc.BATCH_RESULTS_DIR,
        "CACHE_DIR": svc.CACHE_DIR,
    }

    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svc.BATCH_RESULTS_DIR = root
            svc.CACHE_DIR = root / "cache"
            svc.WEB_RESULT_PATH = root / "web_screener_latest.json"
            svc.collect_one_symbol = lambda symbol, **kwargs: _fake_row(symbol)

            def fake_rs(symbols, benchmark="VNINDEX", **kwargs):
                values = {
                    "FPT": (0.50, 1.25, 4.00),
                    "MBB": (-0.25, 2.50, 6.00),
                    "HPG": (0.00, -1.00, None),
                }
                data = []
                for symbol in symbols:
                    rs1d, rs1w, rs1m = values[symbol]
                    available = []
                    if rs1d is not None:
                        available.append("1D")
                    if rs1w is not None:
                        available.append("1W")
                    if rs1m is not None:
                        available.append("1M")
                    data.append({
                        "success": bool(available),
                        "symbol": symbol,
                        "benchmark": benchmark,
                        "as_of_date": "2026-09-08",
                        "rs_1d": rs1d,
                        "rs_1w": rs1w,
                        "rs_1m": rs1m,
                        "available_horizons": available,
                        "missing_horizons": [
                            x for x in ("1D", "1W", "1M") if x not in available
                        ],
                    })
                return {
                    "success": True,
                    "version": "relative-strength-v1",
                    "benchmark": benchmark,
                    "count": len(data),
                    "data": data,
                    "errors": [],
                }

            svc.calculate_relative_strength_many = fake_rs

            result = svc.run_web_screener(
                "FPT,MBB,HPG",
                delay_seconds=0,
            )

            assert result["success"] is True
            assert result["rs_benchmark"] == "VNINDEX"
            assert result["rs_version"] == "relative-strength-v1"
            assert result["rs_coverage_count"] == 3

            assert [row["symbol"] for row in result["data"]] == [
                "MBB", "HPG", "FPT"
            ]
            assert [row["final_score"] for row in result["data"]] == [
                80.47, 64.30, 63.39
            ]

            rows = {row["symbol"]: row for row in result["data"]}
            assert rows["FPT"]["rs_1d"] == 0.50
            assert rows["FPT"]["rs_1w"] == 1.25
            assert rows["FPT"]["rs_1m"] == 4.00
            assert rows["MBB"]["rs_1d"] == -0.25
            assert rows["HPG"]["rs_1m"] is None
            assert rows["HPG"]["rs_missing_horizons"] == ["1M"]

            saved = svc.latest_web_screener()
            assert saved["rs_benchmark"] == "VNINDEX"
            assert saved["data"][0]["symbol"] == "MBB"

        template = (ROOT / "templates" / "screener.html").read_text(
            encoding="utf-8"
        )
        js = (ROOT / "static" / "js" / "screener_page.js").read_text(
            encoding="utf-8"
        )

        assert "<th>An toàn</th>" in template
        assert "RS 1D" in template
        assert "RS 1W" in template
        assert "RS 1M" in template
        assert "rs_1d" in js
        assert "rs_1w" in js
        assert "rs_1m" in js
        assert 'colspan="12"' in js

        print("PASS | web screener RS integration v1")
        print("ranking = Final Score unchanged")
        print("benchmark = VNINDEX")
        print("columns = RS 1D / RS 1W / RS 1M")
        print("partial RS horizon = supported")

    finally:
        for name, value in originals.items():
            setattr(svc, name, value)


if __name__ == "__main__":
    main()
