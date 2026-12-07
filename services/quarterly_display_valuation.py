"""Display-only valuation. Annual FHSC ratios and scorer inputs stay untouched."""
import calendar
from datetime import date
from decimal import Decimal
from services.valuation_ttm_display import number,window,calculate_display_ttm,evidence_records


def _evidence(symbol,period,records):
    return next((r for r in records if r.get("symbol")==symbol.upper() and r.get("period")==period and r.get("scope")=="consolidated" and r.get("reviewed") is True),{})


def _iso(value):
    try:return date.fromisoformat(str(value)[:10])
    except (ValueError,TypeError):return None


def select_price(period,latest_period,technical,chart,published_at=None):
    result={"value_vnd":None,"date":None,"source":technical.get("market_source"),"unit":"VND/share","reason":None,"retrospective":None,"adjusted":None,
            "as_of_time":None,"time_precision":"date",
            "time_note":"Nguồn app chỉ có ngày phiên; chưa xác minh giờ chốt giá."}
    unit=technical.get("price_unit")
    multiplier={"thousand_vnd":Decimal(1000),"VND":Decimal(1),"vnd":Decimal(1)}.get(unit)
    if multiplier is None:return dict(result,reason="Chưa xác định đơn vị giá để quy đổi về đồng/cp.")
    if not window(period):return dict(result,reason="Kỳ BCTC không hợp lệ.")
    year,quarter=int(period[:4]),int(period[-1]);month=quarter*3;end=date(year,month,calendar.monthrange(year,month)[1])
    if period==latest_period:
        price=number(technical.get("last_price"));day=_iso(technical.get("last_date"));selection="Giá đóng cửa gần nhất có sẵn trong app"
    else:
        # Only use a covered historical quarter; never substitute today's price.
        dated=[(_iso(row.get("date")),row) for row in chart]
        dated=[(day,row) for day,row in dated if day is not None]
        if not dated or max(day for day,_ in dated)<end:return dict(result,reason="Lịch sử giá hiện có chưa bao phủ cuối quý đang xem.")
        candidates=[(day,row) for day,row in dated if day<=end and day.year==year and (day.month-1)//3+1==quarter]
        if not candidates:return dict(result,reason="Chưa có giá đóng cửa trong quý đang xem.")
        day,row=max(candidates,key=lambda pair:pair[0]);price=number(row.get("close"));selection="Giá đóng cửa phiên cuối quý trong lịch sử nguồn"
    if price is None or price<=0 or day is None:return dict(result,reason="Thiếu giá đóng cửa dương hoặc ngày giá hợp lệ.")
    published=_iso(published_at)
    if day<end and period==latest_period:return dict(result,reason="Giá mới nhất còn trước cuối kỳ BCTC.")
    return dict(result,value_vnd=float(price*multiplier),value_decimal=str(price*multiplier),date=day.isoformat(),selection=selection,
                retrospective=day<published if published else None,
                publication_date=published.isoformat() if published else None,
                adjustment_note="Nguồn giá chưa xác nhận trạng thái điều chỉnh.")


def calculate_bvps(symbol,period,records):
    r=_evidence(symbol,period,records);equity=r.get("equity",{});shares=r.get("shares",{})
    result={"value":None,"period":period,"unit":"VND/share","reason":"Thiếu vốn chủ thuộc cổ đông phổ thông công ty mẹ hoặc cổ phiếu cuối kỳ đã xác minh."}
    if r.get("input_origin")=="gateway" and not r.get("balance_compatible"):return result
    n=number(shares.get("value"))
    if not n or n<=0 or shares.get("period")!=period or shares.get("definition")!="ordinary_shares_outstanding_end" or not shares.get("source"):return result
    if equity.get("period")!=period or equity.get("unit")!="VND" or not equity.get("source"):return result
    common=number(equity.get("common_parent_equity_vnd"))
    method="Dòng vốn chủ thuộc cổ đông phổ thông công ty mẹ"
    if common is None:
        other=number(equity.get("non_common_equity_vnd"))
        if other is None or other<0 or equity.get("deductions_complete") is not True:return result
        parent=number(equity.get("parent_equity_vnd"))
        if parent is None:
            total=number(equity.get("total_equity_vnd"));minority=number(equity.get("noncontrolling_vnd"))
            if total is None or minority is None or minority<0:return result
            parent=total-minority
        common=parent-other;method="Vốn chủ công ty mẹ sau loại lợi ích không kiểm soát và khoản không thuộc cổ đông phổ thông"
    value=common/n
    return dict(result,value=float(value),value_decimal=str(value),source=r.get("source_label","BCTC hợp nhất đã đối chiếu"),reason=None if value>0 else "BVPS không dương.",equity_common_vnd=str(common),shares_end=str(n),formula=method+" / cổ phiếu phổ thông lưu hành cuối kỳ",evidence={"equity":equity,"shares":shares})


def calculate_quarterly_valuation(symbol,period,latest_period,technical,chart,records):
    evidence=_evidence(symbol,period,records)
    ttm=calculate_display_ttm(symbol,period,records)
    bvps=calculate_bvps(symbol,period,records)
    price=select_price(period,latest_period,technical or {},chart or [],evidence.get("published_at"))
    def multiple(denominator,label,missing):
        result={"value":None,"label":label,"reason":None}
        value=number(denominator.get("value_decimal",denominator.get("value")))
        if value is None:return dict(result,reason=denominator.get("reason") or missing)
        if value<=0:return dict(result,reason=missing+" Mẫu số bằng 0 hoặc âm.")
        numerator=number(price.get("value_decimal"))
        if numerator is None:return dict(result,reason=price.get("reason"))
        ratio=numerator/value
        return dict(result,value=float(ratio),value_decimal=str(ratio))
    from services.valuation_statement_inputs import period_end
    raw = next((r for r in records if r.get("symbol")==symbol.upper() and r.get("period")==period), {})
    missing = raw.get("missing_inputs", [])
    if missing:
        for key,metric in (("eps_ttm",ttm),("bvps",bvps)):
            if metric.get("value") is None: metric["reason"] = (metric.get("reason") or "") + " " + "; ".join(raw.get("metric_missing_inputs",{}).get(key,missing))
    source_status = getattr(records, "source_status", {})
    for metric, tables in [(ttm,("income","balance")),(bvps,("balance",))]:
        failures = [source_status[t] for t in tables if source_status.get(t,{}).get("status")=="source_error"]
        if failures and metric.get("value") is None:
            metric["reason"] = "Không tải được nguồn " + "; ".join(str(f.get("table")) + (" HTTP " + str(f["http_status"]) if f.get("http_status") else " ("+str(f.get("error_type"))+ ")") for f in failures) + ". Chưa thể xác định nguồn thiếu trường."
            metric["diagnostic_category"] = "source_error"
    return {"source_status":source_status,"period":period,"period_end":period_end(period),"scope":raw.get("scope"),
            "published_at":raw.get("published_at"),"input_origin":raw.get("input_origin","reviewed_record" if evidence else None),
            "missing_inputs":missing,"input_diagnostics":raw.get("raw_fields",{}),
            "statement_metadata":{"flow_basis":raw.get("flow_basis"),"accounting_basis_id":raw.get("accounting_basis_id"),"unit":"VND","eps_type":ttm.get("definition","estimated_parent_pat_per_end_share" if ttm.get("kind")=="estimated" else None)},
            "backtest_eligible":bool(price.get("date") and raw.get("published_at") and raw["published_at"]<=price["date"]),
            "price":price,"eps_ttm":ttm,"bvps":bvps,
            "pe":multiple(ttm,"P/E TTM ước tính" if ttm.get("kind")=="estimated" else "P/E TTM","EPS TTM phải dương."),
            "pb":multiple(bvps,"P/B","BVPS phải dương."),
            "method":"Tự tính cho nhóm hiển thị; không dùng tỷ số quý FHSC làm giá trị thay thế."}


def get_quarterly_display_valuation(symbol,period,latest_period,technical,chart):
    try:records=evidence_records()
    except (OSError,ValueError,KeyError):records=[]
    return calculate_quarterly_valuation(symbol,period,latest_period,technical,chart,records)
