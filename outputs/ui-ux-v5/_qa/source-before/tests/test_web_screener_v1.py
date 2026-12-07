from __future__ import annotations

import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _fake_row(symbol: str):
    scores = {
        "FPT": (63.0, True),
        "VCB": (61.0, False),
        "MBB": (81.0, True),
    }
    final, eligible = scores[symbol]
    return {
        "rank": None,
        "eligible_rank": None,
        "symbol": symbol,
        "screening_score": final,
        "final_score": final,
        "fundamental_score": 70.0,
        "valuation_score": 75.0,
        "technical_score": 60.0,
        "risk_score": 80.0,
        "grade": "B",
        "eligible": eligible,
        "action": "WATCH",
        "error": None,
    }


def _load_app():
    import app as app_module

    flask_app = getattr(app_module, "app", None)
    if flask_app is not None and hasattr(flask_app, "test_client"):
        return flask_app

    create_app = getattr(app_module, "create_app", None)
    if callable(create_app):
        flask_app = create_app()
        if flask_app is not None and hasattr(flask_app, "test_client"):
            return flask_app

    raise RuntimeError("Không tìm thấy Flask app/create_app.")


def main():
    import services.screener_service as svc

    original_collect = svc.collect_one_symbol
    original_result_path = svc.WEB_RESULT_PATH
    original_batch_dir = svc.BATCH_RESULTS_DIR
    original_cache_dir = svc.CACHE_DIR

    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svc.BATCH_RESULTS_DIR = root
            svc.CACHE_DIR = root / "cache"
            svc.WEB_RESULT_PATH = root / "web_screener_latest.json"
            svc.collect_one_symbol = lambda symbol, **kwargs: _fake_row(symbol)

            symbols = svc.parse_web_symbols("fpt, VCB; FPT\nMBB")
            assert symbols == ["FPT", "VCB", "MBB"]

            result = svc.run_web_screener(
                "fpt, VCB; FPT\nMBB",
                delay_seconds=0,
            )
            assert result["success"] is True
            assert result["count"] == 3
            assert [row["symbol"] for row in result["data"]] == ["MBB", "FPT", "VCB"]
            assert [row["rank"] for row in result["data"]] == [1, 2, 3]
            assert result["eligible_count"] == 2
            assert svc.latest_web_screener()["count"] == 3

            try:
                svc.parse_web_symbols("ABCD")
                raise AssertionError("ABCD phải bị reject")
            except ValueError:
                pass

            # Route smoke without network.
            import routes.features as features

            original_run = features.run_web_screener
            original_latest = features.latest_web_screener

            try:
                features.run_web_screener = lambda raw, force_refresh=False: result
                features.latest_web_screener = lambda: result

                app = _load_app()
                app.testing = True
                client = app.test_client()

                post = client.post(
                    "/api/screener/run",
                    json={"symbols": "FPT,VCB,MBB"},
                )
                assert post.status_code == 200
                post_json = post.get_json()
                assert post_json["success"] is True
                assert post_json["count"] == 3

                latest = client.get("/api/screener/latest")
                assert latest.status_code == 200
                latest_json = latest.get_json()
                assert latest_json["success"] is True
                assert latest_json["count"] == 3

                page = client.get("/screener")
                assert page.status_code == 200
                html = page.get_data(as_text=True)

                # Current UI v1.1+ uses ticker chips, not the old textarea.
                assert 'id="screenerChipField"' in html
                assert 'id="screenerSymbolInput"' in html
                assert 'id="runScreening"' in html
                assert 'id="reloadScreening"' in html
                assert 'id="screenerForceRefresh"' in html

            finally:
                features.run_web_screener = original_run
                features.latest_web_screener = original_latest

        print("PASS | web screener v1")
        print("symbols =", symbols)
        print(
            "ranking =",
            [(x["rank"], x["symbol"], x["final_score"]) for x in result["data"]],
        )
        print("routes = /api/screener/run, /api/screener/latest")
        print("ui = screenerChipField + screenerSymbolInput")

    finally:
        svc.collect_one_symbol = original_collect
        svc.WEB_RESULT_PATH = original_result_path
        svc.BATCH_RESULTS_DIR = original_batch_dir
        svc.CACHE_DIR = original_cache_dir


if __name__ == "__main__":
    main()
