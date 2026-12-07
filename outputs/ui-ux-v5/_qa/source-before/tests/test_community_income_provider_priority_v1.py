"""V6 replaces community broker scraping with an explicitly configured source."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import pandas as pd
from services.fundamental_data_service import VnstockDataFundamentalService
class StatementRoutingTests(unittest.TestCase):
    def test_statement_method_mapping(self):
        equity=Mock();equity.income_statement.return_value=pd.DataFrame({"year":[2025],"revenue":[1]})
        factory=Mock(return_value=SimpleNamespace(equity=lambda symbol:equity))
        with patch.dict('os.environ',{'FUNDAMENTAL_DATA_SOURCE':'fhsc'}),patch.dict('sys.modules',{'vnstock':SimpleNamespace(Fundamental=factory)}):
            frame=VnstockDataFundamentalService().load_table('HPG','income','quarter')
        equity.income_statement.assert_called_once_with(period='quarter',lang='vi',format='wide')
        self.assertEqual(frame.attrs['provider'],'vnstock6:fhsc')
if __name__=='__main__':unittest.main()
