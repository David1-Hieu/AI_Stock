import unittest,copy
from decimal import Decimal
from services.valuation_ttm_display import evidence_records
from services.quarterly_display_valuation import calculate_quarterly_valuation,select_price,calculate_bvps

PRICE={'last_price':16.2,'last_date':'2026-11-20','price_unit':'thousand_vnd','market_source':'vnstock6:fhsc'}
class QuarterlyComputedTests(unittest.TestCase):
 def compute(self,records=None,technical=None):
  return calculate_quarterly_valuation('PVD','2026-Q3','2026-Q3',PRICE if technical is None else technical,[],copy.deepcopy(evidence_records()) if records is None else records)
 def test_pvd_exact_input_arithmetic(self):
  r=self.compute();self.assertAlmostEqual(r['eps_ttm']['value'],975.4242317055515);self.assertAlmostEqual(r['pe']['value'],16.60815824892307)
  self.assertAlmostEqual(r['bvps']['value'],18526.040638826568);self.assertAlmostEqual(r['pb']['value'],.8744448053324632)
  self.assertEqual(r['bvps']['equity_common_vnd'],'17187389532820');self.assertEqual(r['price']['value_vnd'],16200);self.assertEqual(r['price']['date'],'2026-11-20');self.assertFalse(r['price']['retrospective'])
  self.assertIsNone(r['price']['as_of_time']);self.assertEqual(r['price']['time_precision'],'date');self.assertEqual(r['price']['source'],'vnstock6:fhsc')
  self.assertEqual(r['eps_ttm']['window'],'2025-Q4 – 2026-Q3');self.assertEqual(r['pe']['label'],'P/E TTM ước tính');self.assertNotAlmostEqual(r['pe']['value'],16200/975,places=5)
 def test_missing_profit_does_not_remove_pb(self):
  records=copy.deepcopy(evidence_records());records[0]['profit_inputs']=[];r=self.compute(records)
  self.assertIsNone(r['pe']['value']);self.assertIsNone(r['eps_ttm']['value']);self.assertAlmostEqual(r['pb']['value'],.8744448053324632)
 def test_missing_equity_does_not_remove_eps_or_pe(self):
  records=copy.deepcopy(evidence_records());records[0].pop('equity');r=self.compute(records)
  self.assertIsNone(r['pb']['value']);self.assertAlmostEqual(r['pe']['value'],16.60815824892307)
 def test_eps_nonpositive_not_usable_for_pe(self):
  for value in [0,-100]:
   records=copy.deepcopy(evidence_records());records[0]['verified_ttm']={'definition_verified':True,'window':['2025-Q4','2026-Q1','2026-Q2','2026-Q3'],'source':'verified','definition':'basic_eps_ttm','value':value}
   r=self.compute(records);self.assertIsNone(r['pe']['value']);self.assertIn('0 hoặc âm',r['pe']['reason']);self.assertIsNotNone(r['pb']['value'])
 def test_nonpositive_bvps(self):
  for value in [0,-100]:
   records=copy.deepcopy(evidence_records());records[0]['equity']['common_parent_equity_vnd']=value;r=self.compute(records)
   self.assertIsNone(r['pb']['value']);self.assertIsNotNone(r['pe']['value'])
 def test_direct_parent_equity_preferred_and_no_treasury_double_subtraction(self):
  records=copy.deepcopy(evidence_records());e=records[0]['equity'];e['parent_equity_vnd']=17187389532820;e['total_equity_vnd']=1
  self.assertEqual(calculate_bvps('PVD','2026-Q3',records)['equity_common_vnd'],'17187389532820')
  e['common_parent_equity_vnd']=100;e['non_common_equity_vnd']=99
  self.assertAlmostEqual(calculate_bvps('PVD','2026-Q3',records)['value'],100/927742191)
 def test_missing_deductions_not_assumed_zero(self):
  records=copy.deepcopy(evidence_records());records[0]['equity'].pop('non_common_equity_vnd');self.assertIsNone(self.compute(records)['pb']['value'])
 def test_price_units_and_missing_price(self):
  vnd=dict(PRICE,last_price=16200,price_unit='VND');self.assertEqual(self.compute(technical=vnd)['pe']['value'],self.compute()['pe']['value'])
  for key in ['last_price','price_unit','last_date']:
   p=dict(PRICE);p.pop(key);r=self.compute(technical=p);self.assertIsNone(r['pe']['value']);self.assertIsNone(r['pb']['value']);self.assertIsNotNone(r['eps_ttm']['value'])
 def test_historical_price_last_trading_day_and_retrospective(self):
  chart=[{'date':'2026-06-29','close':18},{'date':'2026-06-30','close':20},{'date':'2026-07-01','close':21}]
  r=select_price('2026-Q2','2026-Q3',PRICE,chart,'2026-07-30');self.assertEqual(r['value_vnd'],20000);self.assertEqual(r['date'],'2026-06-30');self.assertTrue(r['retrospective'])
  self.assertIsNone(select_price('2026-Q1','2026-Q3',PRICE,chart)['value_vnd'])
 def test_general_symbol_same_rules(self):
  records=copy.deepcopy(evidence_records());records[0]['symbol']='OTHER';r=calculate_quarterly_valuation('OTHER','2026-Q3','2026-Q3',PRICE,[],records)
  self.assertAlmostEqual(r['pb']['value'],self.compute()['pb']['value'])
  self.assertIsNone(calculate_quarterly_valuation('ACB','2026-Q3','2026-Q3',PRICE,[],records)['pe']['value'])
