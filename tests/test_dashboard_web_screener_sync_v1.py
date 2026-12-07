from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_app():
    import app as app_module
    flask_app = getattr(app_module, "app", None)
    if flask_app is not None and hasattr(flask_app, "test_client"):
        return flask_app
    create_app = getattr(app_module, "create_app", None)
    if callable(create_app):
        return create_app()
    raise RuntimeError("Không tìm thấy Flask app/create_app.")


def main():
    import routes.features as features

    original_web = features.latest_web_screener
    original_batch = features.latest_screening_rows

    try:
        web_rows = [
            {"symbol": "FPT", "final_score": 63.39, "grade": "C"},
            {"symbol": "MBB", "final_score": 80.47, "grade": "A"},
            {"symbol": "HPG", "final_score": 64.30, "grade": "C"},
        ]
        batch_rows = [
            {"symbol": "VNM", "final_score": 99.0, "grade": "A"},
        ]

        features.latest_web_screener = lambda: {
            "success": True,
            "source": "web_screener",
            "generated_at": "2026-09-09T08:30:00+07:00",
            "data": web_rows,
        }
        features.latest_screening_rows = lambda: batch_rows

        app = _load_app()
        app.testing = True
        client = app.test_client()

        response = client.get("/api/dashboard/summary")
        assert response.status_code == 200
        body = response.get_json()

        assert body["screening_source"] == "web_screener"
        assert body["screening_generated_at"] == "2026-09-09T08:30:00+07:00"
        assert [row["symbol"] for row in body["top_stocks"]] == ["MBB", "HPG", "FPT"]

        features.latest_web_screener = lambda: None
        response2 = client.get("/api/dashboard/summary")
        body2 = response2.get_json()

        assert response2.status_code == 200
        assert body2["screening_source"] == "batch_results"
        assert [row["symbol"] for row in body2["top_stocks"]] == ["VNM"]

        print("PASS | dashboard follows web screener v1")
        print("web top =", [row["symbol"] for row in body["top_stocks"]])
        print("fallback =", [row["symbol"] for row in body2["top_stocks"]])
    finally:
        features.latest_web_screener = original_web
        features.latest_screening_rows = original_batch


if __name__ == "__main__":
    main()
