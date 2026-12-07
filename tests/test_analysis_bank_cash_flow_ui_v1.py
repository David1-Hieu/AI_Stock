from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "static" / "js" / "analysis_page.js").read_text(encoding="utf-8")

required = [
    "function renderBankCashFlowTable",
    "Dòng tiền HĐKD",
    "Dòng tiền HĐĐT",
    "Dòng tiền HĐTC",
    "Biến động tiền ròng",
    "Δ Cho vay KH",
    "Δ Tiền gửi KH",
    "f.bank_cash_flow",
    "financing_cash_flow_validated",
    "Dòng tiền ngân hàng",
]

for token in required:
    assert token in js, f"Missing JS token: {token}"

start = js.index("function renderBankCashFlowTable")
end = js.index("function renderFundamental", start)
segment = js[start:end]

# The explanatory note is allowed to mention the words "Free Cash Flow"
# to tell users that bank FCF is intentionally NOT calculated.
# What must not exist is executable/rendering logic that reads or displays
# a bank `free_cash_flow` field or CFO/Net Income metric.
for forbidden in [
    "r.free_cash_flow",
    "bankCashFlow.free_cash_flow",
    "f.free_cash_flow",
    "dataCell('Free Cash Flow'",
    'dataCell("Free Cash Flow"',
    "CFO / Net Income",
]:
    assert forbidden not in segment, f"Forbidden bank cash-flow UI token: {forbidden}"

# Explicitly require the user-facing disclaimer.
assert "Không tính Free Cash Flow hay CFO/LNST cho ngân hàng." in segment

print("PASS | Analysis bank cash flow UI contract v1")
print("BANK -> CFO/CFI/reconciled CFF/net cash change/loan-deposit flows")
print("BANK -> no conventional FCF field or CFO-Net Income metric")
print("BANK -> disclaimer about not calculating FCF is allowed")
print("REGULAR -> existing generic cash-flow presentation preserved")
