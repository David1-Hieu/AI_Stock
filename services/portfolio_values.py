"""Valuation shared by Portfolio UI and local chat; no fetching or model calls."""
def position_values(row,snapshot):
 snapshot=snapshot or {};current=snapshot.get('close');avg=row.get('avg_cost') or 0;qty=row.get('quantity') or 0
 return {'price_date':snapshot.get('trade_date'),'current_price':current,'price_unit':snapshot.get('price_unit'),'market_value':current*qty if current is not None else None,'pl_percent':((current/avg-1)*100) if current is not None and avg else None,'unrealized_pl':(current-avg)*qty if current is not None else None}
