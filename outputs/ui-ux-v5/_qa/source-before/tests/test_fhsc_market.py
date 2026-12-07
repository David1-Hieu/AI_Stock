import os,unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import pandas as pd
from services.market_data_service import MarketDataService,MarketDataError
from data.providers.vnstock_provider import _standardize

class FHSCMarketTests(unittest.TestCase):
    def frame(self):
        return pd.DataFrame({'time':['2026-11-19T00:00:00Z','2026-11-18T00:00:00Z'],'open':[20,19],'high':[22,21],'low':[19,18],'close':[21,20],'volume':[1234,4567]})
    def test_all_symbols_route_and_units(self):
        for symbol in ['HPG','ACB','MBB']:
            market=Mock();market.equity.return_value.ohlcv.return_value=self.frame()
            factory=Mock(return_value=market)
            with patch.dict(os.environ,{'MARKET_DATA_SOURCE':'fhsc'}),patch.dict('sys.modules',{'vnstock':SimpleNamespace(Market=factory)}):
                frame=MarketDataService().get_price_history(symbol,'2026-11-01','2026-11-20')
            factory.assert_called_once_with('fhsc');market.equity.assert_called_once_with(symbol)
            market.equity.return_value.ohlcv.assert_called_once_with(start='2026-11-01',end='2026-11-20',interval='1D',compat='v5')
            self.assertEqual(frame.iloc[-1]['close'],21);self.assertEqual(frame.iloc[-1]['volume'],1234)
            self.assertEqual(str(frame.iloc[-1]['date'].date()),'2026-11-19')
            self.assertEqual(frame.attrs['price_unit'],'thousand_vnd');self.assertTrue(frame.date.is_monotonic_increasing)
    def test_errors_are_distinct_and_redacted(self):
        for kind,code in [('CredentialError','market_credentials_missing'),('AuthError','market_auth_failed'),('RateLimitError','market_rate_limited'),('RuntimeError','market_source_unavailable')]:
            with patch.dict(os.environ,{'MARKET_DATA_SOURCE':'fhsc'}):service=MarketDataService()
            service.provider=Mock();service.provider.get_ohlcv.side_effect=type(kind,(Exception,),{})('SECRET_VALUE')
            with self.assertRaises(MarketDataError) as caught:service.get_price_history('HPG','2026-11-01','2026-11-20')
            self.assertEqual(caught.exception.code,code);self.assertNotIn('SECRET_VALUE',str(caught.exception))
    def test_fhsc_profile_validation(self):
        from services.symbol_validation_service import _symbols_for_validation,_fhsc_symbol_exists
        unsupported=type('UnsupportedError',(Exception,),{})('unsupported')
        _fhsc_symbol_exists.cache_clear()
        reference=Mock();reference.return_value.company.return_value.info.return_value=pd.DataFrame({'symbol':['HPG']})
        with patch.dict(os.environ,{'MARKET_DATA_SOURCE':'fhsc'}),patch('services.symbol_validation_service._get_listed_symbols',side_effect=unsupported),patch.dict('sys.modules',{'vnstock':SimpleNamespace(Reference=reference)}):
            self.assertIn('HPG',_symbols_for_validation('HPG'))
            self.assertNotIn('XYZ',_symbols_for_validation('XYZ'))
        _fhsc_symbol_exists.cache_clear()
    def test_empty_and_invalid(self):
        with self.assertRaises(ValueError):_standardize(pd.DataFrame(),'fhsc')
        f=self.frame();f['volume']=-1
        with self.assertRaises(ValueError):_standardize(f,'fhsc')
    def test_technical_scope_skips_financial_fetch(self):
        import tempfile
        from app import create_app
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'STOCK_ANALYZE_DB':tmp+'/test.db'}):
            client=create_app().test_client()
            with patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'HPG'}),patch('services.analysis_service.build_technical_bundle',return_value=({'symbol':'HPG','market_source':'vnstock6:fhsc'},[{'close':20}])),patch('services.analysis_service.get_analysis_bundle') as full:
                r=client.get('/api/analysis-data/HPG?scope=technical')
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.get_json()['technical']['market_source'],'vnstock6:fhsc')
                full.assert_not_called()
    def test_backend_errors_have_no_chart(self):
        from services.analysis_service import get_analysis_bundle
        with patch('services.analysis_service.build_technical_bundle',side_effect=MarketDataError('market_credentials_missing','Missing FHSC key')),patch('services.analysis_service._fundamental_summary',return_value=None),patch('monitoring.five_day_analyzer.analyze_symbol',return_value={}):
            data=get_analysis_bundle('HPG')
        self.assertEqual(data['chart'],[]);self.assertIsNone(data['technical'])
        self.assertEqual(data['error_codes']['technical'],'market_credentials_missing')
if __name__=='__main__':unittest.main()
