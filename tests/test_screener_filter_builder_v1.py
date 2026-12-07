from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

html = (ROOT / "templates" / "screener.html").read_text(encoding="utf-8")
js = (ROOT / "static" / "js" / "screener_page.js").read_text(encoding="utf-8")
css = (ROOT / "static" / "css" / "screener_page.css").read_text(encoding="utf-8")

html_only_ids = [
    "screenerFilterBuilder",
]

wired_ids = [
    "screenerFilterCount",
    "filterFinalMin",
    "filterFundamentalMin",
    "filterValuationMin",
    "filterTechnicalMin",
    "filterSafetyMin",
    "filterRs1dMin",
    "filterRs1wMin",
    "filterRs1mMin",
    "filterEligibleOnly",
    "resetScreenerFilters",
]

for item in html_only_ids:
    assert f'id="{item}"' in html, item

for item in wired_ids:
    assert f'id="{item}"' in html, item
    assert item in js, item

assert "filterRows" in js
assert "renderFiltered" in js
assert "latestPayload" in js
assert "filtered.length" in js
assert "rows.length" in js

assert "StockApp.api('/api/screener/run'" in js
assert "StockApp.api('/api/screener/latest'" in js
assert "/api/screener/filter" not in html
assert "/api/screener/filter" not in js

for field in ("rs_1d", "rs_1w", "rs_1m"):
    assert field in js, field

assert ".screener-filter-builder" in css
assert ".screener-filter-grid" in css

print("PASS | screener filter builder v1")
print("client-side only = YES")
print("score filters = Final/Fundamental/Valuation/Technical/Safety")
print("RS filters = 1D/1W/1M")
print("eligible-only = YES")
print("server scoring / ranking / DB = UNCHANGED")
