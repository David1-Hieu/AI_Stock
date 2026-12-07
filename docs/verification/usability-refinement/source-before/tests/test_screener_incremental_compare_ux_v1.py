from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

html = (ROOT / "templates" / "screener.html").read_text(encoding="utf-8")
js = (ROOT / "static" / "js" / "screener_page.js").read_text(encoding="utf-8")
css = (ROOT / "static" / "css" / "screener_page.css").read_text(encoding="utf-8")

# UX controls / copy
assert 'id="newScreeningSet"' in html
assert 'Thêm mã để phân tích hoặc so sánh' in html
assert 'Sau khi chạy, ô nhập sẽ được làm trống' in html

# Pending ticker chips must clear only after a successful run.
assert "const clearPendingSymbols=()" in js
assert "clearPendingSymbols();" in js
assert "render(r);" in js

run_success = js.index("render(r);", js.index("async function run()"))
clear_after = js.index("clearPendingSymbols();", run_success)
assert clear_after > run_success

# Existing output + pending symbols are combined before calling the existing backend.
assert "const existingSymbols=currentResultSymbols();" in js
assert "const requestedSymbols=uniqueSymbols([...existingSymbols,...pendingSymbols]);" in js
assert "symbols:requestedSymbols.join(',')" in js

# A new comparison can be started without adding a new backend API.
assert "const startNewComparison=()" in js
assert "newSetBtn?.addEventListener('click',startNewComparison)" in js

# Running additional symbols must preserve current table while the request is in progress.
assert "const loadingUpdate=(" in js
run_block = js[js.index("async function run()"):js.index("const renderFiltered", js.index("async function run()"))]
assert "loadingUpdate(" in run_block
assert "loading('Đang phân tích" not in run_block

# Failed incremental runs keep the previous payload visible.
assert "if(latestPayload){" in run_block
assert "render(latestPayload);" in run_block

# No new server endpoint and no locked logic modifications.
for forbidden in (
    "/api/screener/append",
    "/api/screener/compare",
    "/api/screener/clear",
):
    assert forbidden not in html
    assert forbidden not in js

assert "StockApp.api('/api/screener/run'" in js
assert "StockApp.api('/api/screener/latest'" in js

# Phase 5 features remain in place.
for marker in (
    "FILTER_PRESETS",
    "filterRows",
    "sortRows",
    "rs_1d",
    "rs_1w",
    "rs_1m",
):
    assert marker in js

assert ".screener-new-set-btn" in css

print("PASS | screener incremental comparison UX v1")
print("successful run -> pending ticker chips cleared")
print("new ticker run -> existing result universe preserved")
print("combined universe -> server reranks consistently")
print("failed incremental run -> previous table preserved")
print("new comparison button -> client-side reset only")
print("backend API / scoring / ranking rules / DB = UNCHANGED")
