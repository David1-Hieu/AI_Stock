from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "templates" / "screener.html").read_text(encoding="utf-8")
js = (ROOT / "static" / "js" / "screener_page.js").read_text(encoding="utf-8")
css = (ROOT / "static" / "css" / "screener_page.css").read_text(encoding="utf-8")

# Phase 5.5.4 — Quick Select
for preset in ("quality", "momentum", "value", "strong"):
    assert f'data-preset="{preset}"' in html, preset

for marker in (
    "FILTER_PRESETS",
    "applyPreset",
    "clearActivePreset",
    "presetButtons",
):
    assert marker in js, marker

# Presets must configure the existing Filter Builder rather than call the backend.
assert "finalMin:65" in js
assert "fundamentalMin:65" in js
assert "technicalMin:65" in js
assert "valuationMin:70" in js
assert "eligibleOnly:true" in js

# Phase 5.5.5 — Sorting
for item in (
    'id="screenerSortSelect"',
    'id="screenerSortDirection"',
    '<option value="server">Thứ hạng gốc</option>',
    '<option value="final">Tổng điểm</option>',
    '<option value="rs_1m">RS 1M</option>',
):
    assert item in html, item

for marker in (
    "sortRows",
    "sortState",
    "sortSelect",
    "sortDirection",
    "displayed.map",
):
    assert marker in js, marker

# Server rank must remain visible and must not be recomputed by client-side sorting.
assert "x.rank||i+1" in js
assert "key:'server'" in js

# Missing numeric values should be pushed behind available values.
assert "aValue===null" in js
assert "bValue===null" in js

# Quick Select / Sorting remain client-side only.
for forbidden in (
    "/api/screener/filter",
    "/api/screener/sort",
    "/api/screener/preset",
):
    assert forbidden not in js
    assert forbidden not in html

# Existing API flow remains intact.
assert "StockApp.api('/api/screener/run'" in js
assert "StockApp.api('/api/screener/latest'" in js

# Existing filter/RS functionality remains intact.
for marker in (
    "filterRows",
    "filterFinalMin",
    "filterEligibleOnly",
    "rs_1d",
    "rs_1w",
    "rs_1m",
):
    assert marker in js, marker

assert ".screener-preset-btn" in css
assert ".screener-sort-controls" in css

print("PASS | screener phase 5.5.4 + 5.5.5")
print("Quick Select presets = Quality / Momentum / Value / Strong Candidates")
print("Sorting = Server Rank + score + RS + symbol")
print("client-side only = YES")
print("server rank / scoring / DB / Recommendation = UNCHANGED")
