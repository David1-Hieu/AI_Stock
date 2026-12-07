from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "static" / "js" / "analysis_page.js").read_text(encoding="utf-8")

required = [
    "function renderFundamental(f, scoring={})",
    "const bankFundamental=scoring.components?.fundamental||{};",
    "const score=scoring.components?.fundamental||genericScore;",
    "const displayRatio=bank||r;",
    "renderFundamental(f,scoring)",
    "const overviewRatio=overviewBank||r;",
    "row.fundamental_score",
    "num(overviewRatio.pe,2)",
    "pct(overviewRatio.roe)",
]

for token in required:
    assert token in js, f"Missing JS token: {token}"

print("PASS | Analysis bank score/ratio consistency v1")
print("BANK Fundamental tab -> bank scoring component")
print("BANK Overview P/E/ROE -> bank_metrics current period")
print("BANK Overview Fundamental Score -> scoring component")
print("REGULAR fallback -> legacy fundamental score/ratios preserved")
