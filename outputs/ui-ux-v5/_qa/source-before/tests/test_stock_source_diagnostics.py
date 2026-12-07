import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.source_diagnostics import upstream_status


class StockSourceDiagnosticsTests(unittest.TestCase):
    def test_status_from_v6_wrapper_and_oapi_cause(self):
        direct = RuntimeError("do not log raw exception")
        direct.http_status = 503
        wrapped = RuntimeError("wrapper")
        wrapped.context = {"http_status": 429}
        self.assertEqual(upstream_status(direct), 503)
        self.assertEqual(upstream_status(wrapped), 429)
        wrapped.context = {}
        wrapped.__cause__ = direct
        self.assertEqual(upstream_status(wrapped), 503)
        direct.__cause__ = wrapped
        direct.http_status = None
        self.assertIsNone(upstream_status(wrapped))
        wrapped.context = {"http_status": "503"}
        self.assertIsNone(upstream_status(wrapped))

    def test_runtime_is_reported_by_serving_process_and_local_only(self):
        from app import create_app
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db"}):
            client = create_app().test_client()
            response = client.get("/api/diagnostics/runtime")
            body = response.get_json()
            self.assertEqual(body["pid"], os.getpid())
            self.assertEqual(body["python"], sys.executable)
            self.assertEqual(response.headers["X-Request-ID"], body["request_id"])
            self.assertNotIn("FHSC_API_KEY", str(body))
            self.assertEqual(client.get("/api/diagnostics/runtime", environ_base={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)

    def test_reference_outage_is_not_a_nonexistent_symbol(self):
        from services import symbol_validation_service as svc
        from app import create_app
        failure = RuntimeError("sensitive URL must stay private")
        failure.context = {"http_status": 503}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db"}), patch.object(svc, "_symbols_for_validation", side_effect=failure):
            self.assertIsNone(svc.validate_analysis_symbol("HPG")["exists"])
            response = create_app().test_client().get("/api/analysis-data/HPG?scope=technical")
            body = response.get_json()
            self.assertEqual(response.status_code, 503)
            self.assertEqual(body["upstream_status"], 503)
            self.assertEqual(body["reason"], "REFERENCE_UNAVAILABLE")
            self.assertNotIn("sensitive", str(body))

    def test_market_outage_keeps_original_status_without_secret(self):
        from app import create_app
        from services.market_data_service import MarketDataService
        failure = RuntimeError("secret URL")
        failure.context = {"http_status": 503}
        market = MarketDataService()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db"}), patch.object(market.provider, "get_ohlcv", side_effect=failure), patch("services.symbol_validation_service.validate_analysis_symbol", return_value={"valid": True, "symbol": "HPG"}), patch("services.analysis_service.build_technical_bundle", side_effect=lambda *a, **k: market.get_price_history("HPG", "2026-11-01", "2026-11-20")):
            response = create_app().test_client().get("/api/analysis-data/HPG?scope=technical")
            body = response.get_json()
            self.assertEqual(response.status_code, 502)
            self.assertEqual(body["upstream_status"], 503)
            self.assertIsNone(body["technical"])
            self.assertEqual(body["chart"], [])
            self.assertNotIn("secret", str(body))

    def test_financial_gateway_retains_wrapped_status_in_request(self):
        from flask import Flask, g
        from services.fundamental_data_service import VnstockDataFundamentalService
        failure = RuntimeError("secret URL")
        failure.context = {"http_status": 503}
        method = SimpleNamespace(ratio=lambda **kwargs: (_ for _ in ()).throw(failure))
        sdk = SimpleNamespace(Fundamental=lambda source: SimpleNamespace(equity=lambda symbol: method))
        with patch.dict(os.environ, {"FUNDAMENTAL_DATA_SOURCE": "fhsc"}), patch.dict(sys.modules, {"vnstock": sdk}), Flask(__name__).test_request_context():
            frame = VnstockDataFundamentalService().load_table("HPG", "ratio", "year")
            self.assertTrue(frame.empty)
            self.assertEqual(frame.attrs["fetch"]["http_status"], 503)
            self.assertEqual(g.financial_errors[0]["http_status"], 503)
            self.assertNotIn("secret", str(g.financial_errors))

    def test_raw_finance_failure_is_not_reported_as_success(self):
        from app import create_app
        from flask import g
        def summary(symbol):
            g.financial_errors = [{"symbol": symbol, "table": "ratio", "period": "year", "http_status": 503}]
            return {"ratios": [], "income": [], "cash_flow": [], "balance": {"total_assets": None}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db"}), patch("fundamental.get_fundamental_summary", side_effect=summary):
            response = create_app().test_client().get("/api/raw-analysis/HPG?type=fundamental")
            self.assertEqual(response.status_code, 502)
            body = response.get_json()
            self.assertFalse(body["success"])
            self.assertEqual(body["errors"][0]["http_status"], 503)

    def test_raw_finance_preserves_valid_partial_balance_and_zero(self):
        from app import create_app
        from flask import g
        def summary(symbol):
            g.financial_errors = [{"table": "ratio", "http_status": 503}]
            return {"ratios": [], "income": [], "cash_flow": [], "balance": {"cash": 0}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db"}), patch("fundamental.get_fundamental_summary", side_effect=summary):
            response = create_app().test_client().get("/api/raw-analysis/HPG?type=fundamental")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["data"]["balance"]["cash"], 0)


if __name__ == "__main__":
    unittest.main()
