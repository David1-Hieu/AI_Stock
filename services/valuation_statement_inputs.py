"""Display-only adapter over the shared FHSC wide-statement gateway.
Do not infer consolidation, quarter/YTD basis, shares or preferred equity.
A reviewed statement record takes precedence as a whole (no mixed revisions).
"""
import calendar
from datetime import date
from services.financial_statement_ids import statement_rows
from services.valuation_ttm_display import number, window, evidence_records

IDS = {
    "profit": ("IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY", "attributable_to_parent_company"),
    "shares": ("BS_ORDINARY_SHARES_OUTSTANDING", "ordinary_shares_outstanding_end"),
    "equity": ("BS_EQUITY", "owners_equity"),
    "minority": ("BS_MINORITY_INTEREST", "noncontrolling_interests"),
    "preferred": ("BS_PREFERRED_SHARES_EQUITY", "preferred_shares_equity"),
    "common": ("BS_COMMON_PARENT_EQUITY", "common_parent_equity"),
}

def period_end(period):
    if not window(period): return None
    y,q=int(period[:4]),int(period[-1]);m=q*3
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()

def normalize_inputs(symbol, income, balance):
    """Accept only explicitly identified same-basis source data, before truncation.
    Optional attrs valuation_metadata must originate in a documented provider
    adapter: scope, flow_basis, accounting_basis_id, published_at per period.
    Missing metadata remains null, never an implied provider guarantee.
    """
    ir,br=statement_rows(income),statement_rows(balance)
    periods=sorted({str(c) for f in (income,balance) for c in f.columns if window(str(c))},reverse=True)
    im=income.attrs.get("valuation_metadata",{});bm=balance.attrs.get("valuation_metadata",{})
    source=income.attrs.get("provider") or balance.attrs.get("provider")
    def field(rows,key,period):
        row=next((rows[i] for i in IDS[key] if i in rows),None)
        if row is None:return {"value":None,"category":"mapping_unresolved","reason":"Chưa ánh xạ được khoản mục: "+" / ".join(IDS[key])}
        unit=str(row.get("unit", ""));v=number(row.get(period))
        allowed={"shares","share","cp","cổ phiếu"} if key=="shares" else {"VND","VNĐ","đồng"}
        reason=None if v is not None and unit in allowed else "Thiếu giá trị hoặc đơn vị chưa xác minh: "+key+" @ "+period
        return {"value":str(v) if reason is None else None,"category":("period_value_missing" if v is None else "unit_unverified") if reason else None,"unit":unit or None,"id":str(row.get("id",row.get("item_id"))),"period":period,"source":source,"reason":reason}
    records=[]
    for period in periods:
        missing=[]
        scope=bm.get("scope")
        basis=im.get("accounting_basis_id")
        same_basis=bool(basis and basis==bm.get("accounting_basis_id"))
        if scope!="consolidated" or im.get("scope")!="consolidated":missing.append("Chưa xác minh phạm vi BCTC hợp nhất")
        if not same_basis:missing.append("Chưa xác minh các kỳ cùng cơ sở kế toán/phiên bản điều chỉnh")
        if im.get("flow_basis") not in {"quarter","ytd"}:missing.append("Chưa xác minh KQKD là quý riêng hay lũy kế")
        inputs=[]
        for p in window(period):
            current=field(ir,"profit",p)
            value=number(current["value"])
            if im.get("flow_basis")=="ytd" and p[-1]!='1':
                previous=p[:-1]+str(int(p[-1])-1);prev=field(ir,"profit",previous)
                value=value-number(prev["value"]) if value is not None and number(prev["value"]) is not None else None
                current["previous_ytd"]=prev
            if value is None:missing.append("Thiếu LNST công ty mẹ: "+p)
            inputs.append({"period":p,"value_vnd":str(value) if value is not None else None,"coefficient":1,"definition":"parent_profit_after_tax","source":source,"raw":current})
        profit_missing=list(missing)
        fields={k:field(br,k,period) for k in ["shares","equity","minority","preferred","common"]}
        shares={"period":period,"value":fields['shares']['value'],"definition":"ordinary_shares_outstanding_end","source":source}
        equity={"period":period,"unit":"VND","source":source,"total_equity_vnd":fields['equity']['value'],"noncontrolling_vnd":fields['minority']['value'],"non_common_equity_vnd":fields['preferred']['value'],"common_parent_equity_vnd":fields['common']['value'],"deductions_complete":fields['preferred']['value'] is not None}
        if fields['shares']['reason']:
            missing.append(fields['shares']['reason']);profit_missing.append(fields['shares']['reason'])
        balance_missing=[]
        if bm.get('scope')!='consolidated':balance_missing.append('Chưa xác minh phạm vi cân đối hợp nhất')
        if not bm.get('accounting_basis_id'):balance_missing.append('Chưa xác minh cơ sở cân đối tại cuối quý')
        if fields['shares']['reason']:balance_missing.append(fields['shares']['reason'])
        if fields['common']['value'] is None:
            equity_missing=[fields[k]['reason'] for k in ['equity','minority','preferred'] if fields[k]['reason']]
            missing.extend(equity_missing);balance_missing.extend(equity_missing)
        records.append({"symbol":symbol.upper(),"period":period,"period_end":period_end(period),"scope":scope,"reviewed":scope=="consolidated", "income_compatible":im.get("scope")=="consolidated" and same_basis and im.get("flow_basis") in {"quarter","ytd"}, "balance_compatible":scope=="consolidated" and bool(bm.get("accounting_basis_id")), "verified_ttm":im.get("verified_ttm",{}).get(period,{}),"input_origin":"gateway","source_label":source,"published_at":im.get('published_at',{}).get(period),"accounting_basis_id":basis if same_basis else None,"flow_basis":im.get('flow_basis'),"profit_inputs":inputs,"shares":shares,"equity":equity,"missing_inputs":missing,"metric_missing_inputs":{"eps_ttm":profit_missing,"bvps":balance_missing},"raw_fields":fields})
    return records

class ValuationInputRecords(list):
    """List-compatible result retaining failures even when no period is readable."""
    def __init__(self, records, source_status):
        super().__init__(records)
        self.source_status = source_status


def collect_valuation_inputs(symbol):
    # Same gateway and Flask cache as the existing financial helpers. One load
    # per statement, not one load per displayed period. Annual scorer untouched.
    from services.fundamental_data_service import load_finance_table
    income=load_finance_table(symbol,"income","quarter","vi")
    balance=load_finance_table(symbol,"balance","quarter","vi")
    automatic=normalize_inputs(symbol,income,balance)
    try: reviewed=[dict(r,input_origin="reviewed_record",period_end=period_end(r['period'])) for r in evidence_records() if r.get('symbol')==symbol.upper()]
    except (OSError,ValueError,KeyError):reviewed=[]
    known={r['period'] for r in reviewed}
    return ValuationInputRecords(reviewed+[r for r in automatic if r['period'] not in known],
        {"income":income.attrs.get("fetch", {"status":"unverified"}), "balance":balance.attrs.get("fetch", {"status":"unverified"})})
