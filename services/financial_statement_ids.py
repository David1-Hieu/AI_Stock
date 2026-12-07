"""Explicit VAS/legacy aliases. Preserve source ids, units, periods and signs."""
import pandas as pd
VAS_ALIASES = {
'IS_NET_INTEREST_INCOME':'net_interest_income',
'IS_NET_FEE_AND_COMMISSION_INCOME':'net_fee_and_commission_income',
'IS_NET_GAIN_LOSS_FROM_FOREIGN_CURRENCIES_AND_GOLD_TRADING':'net_gain_loss_from_foreign_currency_and_gold_dealings',
'IS_NET_GAIN_LOSS_FROM_TRADING_SECURITIES':'net_gain_loss_from_trading_of_trading_securities',
'IS_NET_GAIN_LOSS_FROM_INVESTMENT_SECURITIES':'net_gain_loss_from_disposal_of_investment_securities',
'IS_NET_OTHER_INCOME':'net_other_income_expenses',
'IS_TOTAL_OPERATING_INCOME':'total_operating_income',
'IS_OPERATING_EXPENSES':'general_and_admin_expenses',
'IS_OPERATING_PROFIT_BEFORE_PROVISION_FOR_CREDIT_LOSSES':'net_operating_profit_before_allowance_for_credit_loss',
'IS_PROVISION_FOR_CREDIT_LOSSES':'provision_for_credit_losses',
'IS_PROFIT_BEFORE_TAX':'net_accounting_profit_loss_before_tax',
'IS_NET_PROFIT_AFTER_TAX':'net_profit_loss_after_tax',
'IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY':'attributable_to_parent_company',
}

VAS_ALIASES.update({
'BS_TOTAL_ASSETS':'total_assets',
'BS_CASH_AND_PRECIOUS_METALS':'cash_and_precious_metals',
'BS_BALANCES_WITH_SBV':'balances_with_the_sbv',
'BS_PLACEMENTS_AND_LOANS_TO_CREDIT_INSTITUTIONS':'placements_with_and_loans_to_other_credit_institutions',
'BS_LOANS_TO_CUSTOMERS_GROSS':'loans_and_advances_to_customers',
'BS_LOANS_TO_CUSTOMERS':'loans_and_advances_to_customers_net',
'BS_PROVISION_LOANS_TO_CUSTOMERS':'less_provision_for_losses_on_loans_and_advances_to_customers',
'BS_TRADING_SECURITIES':'trading_securities_net',
'BS_INVESTMENT_SECURITIES':'investment_securities',
'BS_TOTAL_LIABILITIES':'total_liabilities',
'BS_DUE_TO_GOVERNMENT_AND_SBV':'due_to_gov_and_loans_from_sbv',
'BS_PLACEMENTS_AND_BORROWINGS_FROM_CREDIT_INSTITUTIONS':'deposits_and_loans_from_other_credit_institutions',
'BS_CUSTOMER_DEPOSITS':'deposits_from_customers',
'BS_VALUABLE_PAPERS_ISSUED':'convertible_bonds_cds_and_other_valuable_papers_issued',
'BS_EQUITY':'owners_equity',
'BS_CHARTER_CAPITAL':'charter_capital',
'BS_RETAINED_EARNINGS':'retained_earnings',
})

VAS_ALIASES.update({
'CF_NET_CASH_FLOWS_FROM_OPERATING_ACTIVITIES':'net_cash_from_operating_activities',
'CF_NET_CASH_FLOWS_FROM_INVESTING_ACTIVITIES':'net_cash_from_investing_activities',
'CF_PAYMENTS_FOR_FIXED_ASSETS':'purchases_of_fixed_assets_and_other_long_term_assets',
'CF_CASH_AND_CASH_EQUIVALENTS_AT_BEGINNING_OF_PERIOD':'cash_and_cash_equivalents_at_the_beginning_of_period',
'CF_CASH_AND_CASH_EQUIVALENTS_AT_END_OF_PERIOD':'cash_and_cash_equivalents_at_end_of_the_period',
'CF_EFFECT_OF_FOREIGN_EXCHANGE_DIFFERENCES':'effect_of_foreign_exchange_differences',
'CF_INCREASE_DECREASE_IN_LOANS_TO_CUSTOMERS':'increase_decrease_in_loans_and_advances_to_customers',
'CF_INCREASE_DECREASE_IN_CUSTOMER_DEPOSITS':'increase_decrease_in_deposits_from_customers',
'CF_INCREASE_DECREASE_IN_PLACEMENTS_AND_LOANS_TO_CREDIT_INSTITUTIONS':'increase_decrease_in_placements_with_and_loans_to_other_credit_institutions',
'CF_INCREASE_DECREASE_IN_PLACEMENTS_AND_BORROWINGS_FROM_CREDIT_INSTITUTIONS':'increase_decrease_in_placements_and_loans_from_other_credit_institutions',
'CF_INCREASE_DECREASE_IN_VALUABLE_PAPERS_ISSUED':'increase_decrease_in_valuable_papers_issued',
})

def field_evidence(rows, fields, period):
    evidence={}
    for field, aliases in fields.items():
        found=next((rows[a] for a in aliases if a in rows),None)
        if found is None:
            evidence[field]={"value":None,"period":period,"reason":"missing_statement_item","expected_ids":list(aliases)}
        else:
            value=found.get(period)
            evidence[field]={"id":str(found.get('id') or found.get('item_id')),"period":period,"unit":str(found.get('unit') or 'source_unspecified'),"value":None if pd.isna(value) else float(value),"reason":"missing_period_value" if pd.isna(value) else None}
    return evidence

def normalize_statement_ids(frame):
    result=frame.copy()
    if 'id' in result:
        mapped=result['id'].astype(str).str.strip().str.upper().map(VAS_ALIASES)
        existing=result['item_id'] if 'item_id' in result else pd.Series(None,index=result.index,dtype=object)
        result['item_id']=mapped.where(mapped.notna(),existing)
    return result

def statement_rows(frame):
    frame=normalize_statement_ids(frame)
    rows={}
    for _,row in frame.iterrows():
        for key in ('id','item_id'):
            value=row.get(key)
            if pd.notna(value) and str(value).strip():rows.setdefault(str(value).strip(),row)
    return rows
