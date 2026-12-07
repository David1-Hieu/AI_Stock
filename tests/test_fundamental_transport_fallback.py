import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import pandas as pd
from services.fundamental_data_service import VnstockDataFundamentalService
class FundamentalV6Tests(unittest.TestCase):
    def test_configured_v6_source(self):
        method=Mock(return_value=pd.DataFrame({"year":[2025],"pe":[8.0]}))
        fundamental=Mock(return_value=SimpleNamespace(equity=lambda s:SimpleNamespace(ratio=method)))
        with patch.dict("os.environ",{"FUNDAMENTAL_DATA_SOURCE":"fhsc"}),patch.dict("sys.modules",{"vnstock":SimpleNamespace(Fundamental=fundamental)}):
            result=VnstockDataFundamentalService().load_table("ACB","ratio","year")
        self.assertEqual(result.attrs["provider"],"vnstock6:fhsc")
        fundamental.assert_called_once_with("fhsc")
        method.assert_called_once_with(period="year")
    def test_unconfigured_no_network(self):
        with patch.dict("os.environ",{"FUNDAMENTAL_DATA_SOURCE":""}):
            self.assertTrue(VnstockDataFundamentalService().load_table("ACB","ratio","year").empty)
    def test_duplicate_reporting_periods_are_rejected(self):
        from fundamental import _standardize_finance_table
        with self.assertRaisesRegex(ValueError,"trùng"):
            _standardize_finance_table(pd.DataFrame([["P/E",8,9]],columns=["item","2018","2018"]),"ratio")
if __name__=="__main__":unittest.main()
