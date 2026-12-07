from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "static" / "js" / "analysis_page.js").read_text(encoding="utf-8")

required = [
    "function renderBankBalanceTable",
    "Tổng tài sản",
    "Cho vay KH",
    "Dự phòng cho vay",
    "Tiền gửi KH",
    "Tổng nợ phải trả",
    "Vốn chủ sở hữu",
    "CK đầu tư",
    "Liên ngân hàng",
    "Giấy tờ có giá",
    "f.bank_balance",
    "bank?renderBankBalanceTable(bankBalance):",
]

for token in required:
    assert token in js, f"Missing JS token: {token}"

# Regular-company balance labels must still exist in the fallback branch.
for token in [
    "Tiền & tương đương tiền",
    "Bảng cân đối kế toán",
]:
    assert token in js, f"Missing regular-company fallback token: {token}"

print("PASS | Analysis bank balance UI contract v1")
print("BANK -> bank-specific balance table")
print("REGULAR -> existing generic balance panel preserved")
