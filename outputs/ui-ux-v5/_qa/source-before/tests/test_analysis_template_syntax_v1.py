from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app

template_path = ROOT / "templates" / "stock_analysis.html"
html = template_path.read_text(encoding="utf-8")

# Exact Jinja expression must be syntactically valid.
assert 'value="{{ symbol or \'\' }}"' in html
assert 'value="{{ symbol or \'\'}"' not in html

app = create_app()
app.config.update(TESTING=True)

with app.test_client() as client:
    landing = client.get("/analysis")
    assert landing.status_code == 200, landing.data[:500]
    landing_text = landing.get_data(as_text=True)
    assert 'placeholder="Ví dụ: ACB"' in landing_text
    assert 'value=""' in landing_text

    symbol_page = client.get("/analysis/HPG")
    assert symbol_page.status_code == 200, symbol_page.data[:500]
    symbol_text = symbol_page.get_data(as_text=True)
    assert 'value="HPG"' in symbol_text
    assert "Phân tích cổ phiếu" in symbol_text

print("PASS | analysis template syntax regression v1")
print("/analysis -> HTTP 200")
print("/analysis/HPG -> HTTP 200")
print("Jinja symbol input -> valid")
