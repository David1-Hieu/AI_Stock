import unittest
from unittest.mock import patch
import pandas as pd
from services import symbol_validation_service as svc
class ReferenceV6Tests(unittest.TestCase):
    def tearDown(self):svc.clear_symbol_validation_cache()
    def test_dnse_reference_shape(self):
        svc.clear_symbol_validation_cache()
        with patch("services.reference_service.get_equity_listing",return_value=pd.DataFrame({"symbol":["ACB","HPG"]})):
            self.assertEqual(svc._get_listed_symbols(),frozenset({"ACB","HPG"}))
            self.assertEqual(svc.validate_analysis_symbol("ZZZ")["reason"],"SYMBOL_NOT_FOUND")
    def test_unavailable_preserves_error(self):
        svc.clear_symbol_validation_cache()
        with patch("services.reference_service.get_equity_listing",return_value=pd.DataFrame()):
            self.assertEqual(svc.validate_analysis_symbol("ACB")["reason"],"REFERENCE_UNAVAILABLE")
if __name__=="__main__":unittest.main()
