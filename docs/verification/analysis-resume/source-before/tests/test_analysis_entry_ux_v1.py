from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
pages = (ROOT / "routes" / "pages.py").read_text(encoding="utf-8")
html = (ROOT / "templates" / "stock_analysis.html").read_text(encoding="utf-8")
js = (ROOT / "static" / "js" / "analysis_page.js").read_text(encoding="utf-8")
css = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")

assert 'return redirect("/analysis/FPT")' not in pages
assert 'symbol=""' in pages
assert 'title="Phân tích cổ phiếu"' in pages

assert "window.CURRENT_SYMBOL || 'FPT'" not in js
assert "window.CURRENT_SYMBOL || ''" in js
assert 'placeholder="Ví dụ: ACB"' in html

assert "Đang tải dữ liệu {{ symbol }}" not in html
assert "Đang lấy dữ liệu kỹ thuật và báo cáo tài chính." not in html
assert 'id="analysisLoadingText"' in html
assert ".analysis-loading[hidden]{display:none!important}" in css

assert "Đã tải biểu đồ giá." in js
assert "Đã tải báo cáo tài chính." in js
assert ".analysis-status.success" in css
assert "if(symbol){" in js
assert "Nhập mã cổ phiếu để bắt đầu phân tích." in js

assert '@pages_bp.get("/analysis/<symbol>")' in pages
assert "/api/analysis-data/" in js

print("PASS | analysis entry UX v1")
print("/analysis -> neutral landing page")
print("default FPT -> REMOVED")
print("loading copy -> single generic line")
print("loading hidden state -> FIXED")
print("success status -> separate price/financial completion")
print("symbol-specific analysis/API -> UNCHANGED")
