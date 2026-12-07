import unittest,copy
from services.valuation_ttm_display import calculate_display_ttm,evidence_records,get_display_ttm,window

class TTMDisplayTests(unittest.TestCase):
 def test_pvd_reviewed_inputs_compute_not_hardcoded_eps(self):
  result=get_display_ttm('PVD','2026-Q3')
  self.assertEqual(result['kind'],'estimated');self.assertEqual(result['window'],'2025-Q4 – 2026-Q3')
  self.assertEqual(result['profit_ttm_vnd'],'904942213877');self.assertEqual(result['shares_end'],'927742191')
  self.assertAlmostEqual(result['value'],975.4242317055515);self.assertEqual(round(result['value']),975)
  changed=copy.deepcopy(evidence_records());changed[0]['shares']['value']*=2
  self.assertAlmostEqual(calculate_display_ttm('PVD','2026-Q3',changed)['value'],result['value']/2)
 def test_no_cross_period_or_cross_symbol_fallback(self):
  for symbol,period in [('PVD','2026-Q2'),('HPG','2026-Q2'),('ACB','2026-Q3')]:
   result=get_display_ttm(symbol,period);self.assertIsNone(result['value']);self.assertEqual(result['kind'],'unavailable')
  self.assertEqual(get_display_ttm('PVD','2026-Q2')['window'],'2025-Q3 – 2026-Q2')
 def test_missing_shares_zero_and_missing_profit(self):
  for mutation in ['missing','zero','missingprofit','unreviewed']:
   records=copy.deepcopy(evidence_records());r=records[0]
   if mutation=='missing':r.pop('shares')
   if mutation=='zero':r['shares']['value']=0
   if mutation=='missingprofit':r['profit_inputs'].pop()
   if mutation=='unreviewed':r['reviewed']=False
   self.assertIsNone(calculate_display_ttm('PVD','2026-Q3',records)['value'])
 def test_four_quarters_and_zero_profit_are_valid(self):
  r=copy.deepcopy(evidence_records()[0]);r['profit_inputs']=[{'period':p,'coefficient':1,'value_vnd':0,'source':'verified source','definition':'parent_profit_after_tax'} for p in window('2026-Q3')]
  self.assertEqual(calculate_display_ttm('PVD','2026-Q3',[r])['value'],0)
  r['profit_inputs'][0]['period']='2024-Q4';self.assertIsNone(calculate_display_ttm('PVD','2026-Q3',[r])['value'])
 def test_missing_evidence_file_returns_unavailable(self):
  from unittest.mock import patch
  with patch('services.valuation_ttm_display.evidence_records',side_effect=OSError):
   self.assertIsNone(get_display_ttm('PVD','2026-Q3')['value'])
 def test_verified_ttm_has_priority_only_with_confirmed_definition(self):
  r=copy.deepcopy(evidence_records()[0]);r['verified_ttm']={'value':123,'window':window('2026-Q3'),'source':'verified report','definition':'basic_eps_ttm','definition_verified':True}
  self.assertEqual(calculate_display_ttm('PVD','2026-Q3',[r])['kind'],'verified')
  r['verified_ttm']['definition_verified']=False;self.assertEqual(calculate_display_ttm('PVD','2026-Q3',[r])['kind'],'estimated')
