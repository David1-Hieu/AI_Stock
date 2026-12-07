import unittest
from unittest.mock import Mock,patch
import pandas as pd
from services.financial_statement_ids import normalize_statement_ids
from services.bank_income_statement import get_bank_income_statement
from services.bank_balance_sheet import get_bank_balance_sheet
from services.bank_cash_flow import get_bank_cash_flow
class BankVAS(unittest.TestCase):
 def test_income_preserves_negative_expense_period_and_unit(self):
  f=pd.DataFrame([{'id':'IS_TOTAL_OPERATING_INCOME','unit':'VND','2026-Q3':1000},{'id':'IS_OPERATING_EXPENSES','unit':'VND','2026-Q3':-250}])
  service=Mock();service.load_table.return_value=f
  with patch('services.bank_income_statement.get_fundamental_data_service',return_value=service):r=get_bank_income_statement('ACB',1)[0]
  self.assertEqual(r['toi'],1000);self.assertEqual(r['operating_expense'],-250)
  self.assertEqual(r['field_evidence']['toi']['id'],'IS_TOTAL_OPERATING_INCOME')
 def test_balance_gross_net_allowance_distinct(self):
  f=pd.DataFrame([{'id':'BS_LOANS_TO_CUSTOMERS_GROSS','2026-Q3':1000},{'id':'BS_LOANS_TO_CUSTOMERS','2026-Q3':980},{'id':'BS_PROVISION_LOANS_TO_CUSTOMERS','2026-Q3':-20}])
  service=Mock();service.load_table.return_value=f
  with patch('services.bank_balance_sheet.get_fundamental_data_service',return_value=service):r=get_bank_balance_sheet('ACB',1)[0]
  self.assertEqual(r['customer_loans_gross'],1000);self.assertEqual(r['customer_loans_net'],980);self.assertEqual(r['loan_loss_allowance'],-20)
 def test_explicit_cff_does_not_alias_net_cash_change(self):
  f=pd.DataFrame([{'id':'CF_NET_CASH_FLOWS_FROM_FINANCING_ACTIVITIES','2026-Q3':50},{'id':'CF_NET_CASH_FLOWS_DURING_THE_PERIOD','2026-Q3':999}])
  service=Mock();service.load_table.return_value=f
  with patch('services.bank_cash_flow.get_fundamental_data_service',return_value=service):r=get_bank_cash_flow('ACB',1)[0]
  self.assertEqual(r['financing_cash_flow'],50);self.assertIsNone(r['financing_cash_flow_candidate'])
 def test_legacy_ids_still_work_and_source_id_preserved(self):
  f=pd.DataFrame([{'id':'IS_NET_INTEREST_INCOME','2026-Q3':7},{'item_id':'legacy_unknown','2026-Q3':8}])
  n=normalize_statement_ids(f)
  self.assertEqual(n.iloc[0]['id'],'IS_NET_INTEREST_INCOME');self.assertEqual(n.iloc[0]['item_id'],'net_interest_income')
  self.assertEqual(n.iloc[1]['item_id'],'legacy_unknown')
if __name__=='__main__':unittest.main()
