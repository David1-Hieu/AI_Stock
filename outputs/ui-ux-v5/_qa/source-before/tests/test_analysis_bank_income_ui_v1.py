from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "static" / "js" / "analysis_page.js").read_text(encoding="utf-8")

required = [
    "function renderBankIncomeTable",
    "TOI",
    "Thu nhập lãi thuần",
    "LN trước dự phòng",
    "Dự phòng tín dụng",
    "LNTT",
    "LNST",
    "f.bank_income",
    "bank?renderBankIncomeTable(bankIncome):renderIncomeTable(f.income||[])",
]

for token in required:
    assert token in js, f"Missing JS token: {token}"

print("PASS | Analysis bank income UI contract v1")
print("BANK -> TOI/NII/PPOP/Provision/PBT/PAT table")
print("REGULAR -> existing Revenue/Gross Profit/Net Income table")
