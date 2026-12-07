import unittest
from unittest.mock import patch
import pandas as pd
import fundamental
from screening.scoring_engine import score_stock

class MissingFinancialTests(unittest.TestCase):
    def tearDown(self):fundamental._FINANCE_TABLE_CACHE.clear()
    def test_legacy_summary_does_not_grade_missing_as_d(self):
        result=fundamental.score_fundamentals('PVD',ratios=[],income=[],balance={})
        self.assertIsNone(result['score']);self.assertIsNone(result['grade'])
        self.assertFalse(result['available'])
    def test_empty_components_have_no_score_or_final_grade(self):
        result=score_stock('PVD',{'last_price':16.2,'indicators':{'rsi':37.5,'ema20':17,'ema50':18,'ema200':20}}, {'ratios':[],'income':[]})
        self.assertIsNone(result['components']['fundamental']['score'])
        self.assertIsNone(result['components']['valuation']['score'])
        self.assertIsNotNone(result['components']['technical']['score'])
        self.assertIsNone(result['final_score']);self.assertIsNone(result['grade'])
        self.assertFalse(result['eligible'])
    def test_zero_observation_is_not_missing(self):
        result=score_stock('PVD',None,{'ratios':[{'roe':0,'roa':0,'eps':0,'net_margin':0,'pe':0,'pb':0}]})
        self.assertTrue(result['components']['fundamental']['available'])
        self.assertEqual(result['components']['fundamental']['score'],0)
    def test_empty_fetch_does_not_poison_cache(self):
        fundamental._FINANCE_TABLE_CACHE.clear()
        with patch('fundamental._service_load_finance_table',side_effect=[pd.DataFrame(),pd.DataFrame({'year':[2025],'pe':[8.]})]) as loader:
            self.assertTrue(fundamental._load_finance_table('PVD','ratio','year').empty)
            self.assertFalse(fundamental._load_finance_table('PVD','ratio','year').empty)
            self.assertEqual(loader.call_count,2)
    def test_cache_separated_by_source(self):
        fundamental._FINANCE_TABLE_CACHE.clear()
        with patch('fundamental._service_load_finance_table',return_value=pd.DataFrame({'year':[2025],'pe':[8.]})) as loader:
            for source in ['source_a','source_b']:
                with patch.dict('os.environ',{'FUNDAMENTAL_DATA_SOURCE':source}):
                    fundamental._load_finance_table('PVD','ratio','year')
            self.assertEqual(loader.call_count,2)
if __name__=='__main__':unittest.main()
