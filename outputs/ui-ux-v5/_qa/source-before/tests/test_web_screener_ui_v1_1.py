from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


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
    template = (PROJECT_ROOT / "templates" / "screener.html").read_text(encoding="utf-8")
    js = (PROJECT_ROOT / "static" / "js" / "screener_page.js").read_text(encoding="utf-8")
    css = (PROJECT_ROOT / "static" / "css" / "screener_page.css").read_text(encoding="utf-8")

    for anchor in (
        'id="screenerChipField"',
        'id="screenerChips"',
        'id="screenerSymbolInput"',
        'id="screenerTickerCount"',
        'id="screenerForceRefresh"',
        'id="runScreening"',
        'Tùy chọn dữ liệu',
        'Làm mới dữ liệu',
    ):
        assert anchor in template, anchor

    for anchor in (
        "DEFAULT_SYMBOLS",
        "renderChips",
        "addTokens",
        "requestedSymbols.join(',')",
        "/api/screener/run",
        "/api/screener/latest",
    ):
        assert anchor in js, anchor

    for anchor in (
        "#111b2a",
        "#24334a",
        "#5ee1b3",
        ".screener-chip-field",
        ".screener-chip",
        ".screener-options-popover",
        "@media (max-width: 820px)",
    ):
        assert anchor in css, anchor

    app = _load_app()
    app.testing = True
    client = app.test_client()
    page = client.get("/screener")
    assert page.status_code == 200

    html = page.get_data(as_text=True)
    assert "screener_page.css" in html
    assert 'id="screenerChipField"' in html
    assert "Làm mới dữ liệu" in html

    print("PASS | web screener UI/UX v1.1")
    print("palette = navy #111b2a / border #24334a / accent #5ee1b3")
    print("input = ticker chips")
    print("cache option = advanced 'Làm mới dữ liệu'")


if __name__ == "__main__":
    main()
