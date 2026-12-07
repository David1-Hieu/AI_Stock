"""Display-only TTM values from explicitly reviewed public statement inputs.
No provider value is overwritten; no score consumes this result.
"""
import json,re
from pathlib import Path
from decimal import Decimal, InvalidOperation
from functools import lru_cache

@lru_cache(maxsize=1)
def evidence_records():
    path=Path(__file__).resolve().parents[1]/"config/valuation_statement_evidence.json"
    return json.loads(path.read_text(encoding="utf-8"))["records"]

def window(period):
    match=re.fullmatch(r"(20\d{2})-Q([1-4])",str(period))
    if not match:return None
    year,quarter=map(int,match.groups());end=year*4+quarter-1;start=end-3
    return [f"{n//4}-Q{n%4+1}" for n in range(start,end+1)]

def number(value):
    try:
        result=Decimal(str(value))
        return result if result.is_finite() else None
    except (InvalidOperation,ValueError):return None

def calculate_display_ttm(symbol,period,records):
    periods=window(period)
    result={"value":None,"kind":"unavailable","label":"EPS TTM","period":period,
            "window":f"{periods[0]} – {periods[-1]}" if periods else None,
            "unit":"VND/share","source":None,
            "reason":"Chưa đủ đầu vào BCTC hợp nhất đã đối chiếu cho cửa sổ này; không dùng EPS riêng quý hoặc số năm thay thế."}
    if not periods:return result
    evidence=next((r for r in records if r.get("symbol")==symbol.upper() and r.get("period")==period and r.get("scope")=="consolidated" and r.get("reviewed") is True),None)
    if not evidence:return result
    verified=evidence.get("verified_ttm",{})
    if verified.get("definition_verified") is True and verified.get("window")==periods and verified.get("source") and verified.get("definition") in {"basic_eps_ttm","diluted_eps_ttm"}:
        value=number(verified.get("value"))
        if value is not None:
            return dict(result,value=float(value),value_decimal=str(value),kind="verified",source=verified["source"],definition=verified["definition"],reason=None)
    if evidence.get("input_origin")=="gateway" and not evidence.get("income_compatible"):return result
    shares=evidence.get("shares",{});count=number(shares.get("value"))
    if count is None or count<=0 or shares.get("definition")!="ordinary_shares_outstanding_end" or shares.get("period")!=period or not shares.get("source"):return result
    inputs=evidence.get("profit_inputs",[])
    # Accept four separate quarters, or FY(previous)-YTD(previous)+YTD(current).
    year,quarter=map(int,re.fullmatch(r"(20\d{2})-Q([1-4])",period).groups())
    expected={p:1 for p in periods}
    pattern={f"{year-1}-FY":1,f"{year-1}-{quarter*3}M":-1,f"{year}-{quarter*3}M":1}
    if quarter==4:pattern={f"{year}-FY":1}
    actual={i.get("period"):i.get("coefficient") for i in inputs}
    if len(actual)!=len(inputs) or actual not in [expected,pattern]:return result
    profit=Decimal(0)
    for item in inputs:
        value=number(item.get("value_vnd"))
        if value is None or item.get("definition")!="parent_profit_after_tax" or not item.get("source"):return result
        profit+=value*item["coefficient"]
    value=profit/count
    return dict(result,value=float(value),value_decimal=str(value),kind="estimated",label="EPS TTM ước tính",
                source=evidence.get("source_label", "BCTC hợp nhất đã đối chiếu"),
                formula="LNST công ty mẹ 4 quý / cổ phiếu lưu hành cuối kỳ",reason=None,
                profit_ttm_vnd=str(profit),shares_end=str(count),evidence=evidence,
                caveat="Ước tính theo cổ phiếu cuối kỳ; chưa xác nhận tử số EPS cơ bản và bình quân gia quyền đã điều chỉnh.")

def get_display_ttm(symbol,period):
    try:
        records=evidence_records()
    except (OSError, ValueError, KeyError):
        records=[]
    return calculate_display_ttm(symbol,period,records)
