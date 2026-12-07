"""Optional Silver risk metrics; never replaces existing technical/scoring formulas."""
import logging
import math
logger=logging.getLogger(__name__)
def risk_summary(prices):
    if len(prices)<30:return {"available":False,"reason":"insufficient_history"}
    try:
        from vnstock_quant import risk
        returns=prices.pct_change().dropna()
        values={"annual_volatility":float(risk.annual_volatility(returns,frequency="D")),"max_drawdown":float(risk.max_drawdown(returns,frequency="D"))}
        if not all(math.isfinite(v) for v in values.values()):raise ValueError('Non-finite risk')
        return {"available":True,"provider":"vnstock_quant","observations":len(returns),"unit":"fraction","price_basis":"provider_close_adjustment_unverified",**values}
    except Exception as exc:
        logger.warning('Silver risk unavailable type=%s',type(exc).__name__)
        return {"available":False,"reason":"quant_unavailable"}
