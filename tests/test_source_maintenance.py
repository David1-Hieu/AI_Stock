import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from services.source_diagnostics import source_service_notice, service_notice_message

NOTICE = "Hệ thống đang nâng cấp, vui lòng quay trở lại trong khung giờ 06h00 - 23h59."


def maintenance_error(status=503, message=NOTICE):
    exc = RuntimeError("do not expose raw URLs or secrets")
    exc.context = {"http_status": status}
    exc.message = message
    return exc


class MaintenanceNoticeTests(unittest.TestCase):
    def test_notice_window_comes_from_provider_not_a_hardcoded_schedule(self):
        for message, start, end in [(NOTICE, "06:00", "23:59"), ("Đang bảo trì. 07:30–22:45", "07:30", "22:45")]:
            notice = source_service_notice(maintenance_error(message=message))
            self.assertEqual(notice["kind"], "maintenance")
            self.assertEqual(notice["service_window"], {"start": start, "end": end})
            self.assertIn(start, service_notice_message(notice, "fhsc"))

    def test_unrelated_503_and_auth_failure_do_not_become_maintenance(self):
        self.assertIsNone(source_service_notice(maintenance_error(message="Service unavailable")))
        self.assertIsNone(source_service_notice(maintenance_error(status=401)))

    def test_wrapped_notice_does_not_echo_raw_secrets_or_invalid_times(self):
        inner = maintenance_error(message=NOTICE + " SECRET_VALUE")
        outer = RuntimeError("wrapper")
        outer.__cause__ = inner
        notice = source_service_notice(outer)
        self.assertNotIn("SECRET_VALUE", str(notice))
        self.assertNotIn("SECRET_VALUE", service_notice_message(notice, "fhsc"))
        self.assertNotIn("service_window", source_service_notice(maintenance_error(message="Đang bảo trì 29h00 - 23h99")))
        inner.__cause__ = outer
        inner.message = "no notice"
        self.assertIsNone(source_service_notice(outer))

    def test_analysis_exposes_notice_without_changing_validation_contract(self):
        from app import create_app
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"STOCK_ANALYZE_DB": tmp + "/db", "MARKET_DATA_SOURCE": "fhsc"}), patch("services.symbol_validation_service._symbols_for_validation", side_effect=maintenance_error()):
            response = create_app().test_client().get("/api/analysis-data/HPG?scope=technical")
            body = response.get_json()
            self.assertEqual(response.status_code, 503)
            self.assertEqual(body["reason"], "REFERENCE_UNAVAILABLE")
            self.assertEqual(body["upstream_status"], 503)
            self.assertEqual(body["source_notice"]["kind"], "maintenance")
            self.assertIn("06:00", body["error"])
            self.assertNotIn("do not expose", body["error"])

    def test_price_error_keeps_maintenance_reason_and_missing_data(self):
        from services.market_data_service import MarketDataService, MarketDataError
        with patch.dict(os.environ, {"MARKET_DATA_SOURCE": "fhsc"}):
            service = MarketDataService()
        service.provider = Mock()
        service.provider.get_ohlcv.side_effect = maintenance_error()
        with self.assertRaises(MarketDataError) as result:
            service.get_price_history("HPG", "2026-11-19", "2026-11-20")
        self.assertEqual(result.exception.code, "market_source_maintenance")
        self.assertEqual(result.exception.upstream_status, 503)
        self.assertEqual(result.exception.source_notice["service_window"]["start"], "06:00")

    def test_screener_surfaces_notice_and_does_not_persist_failed_run(self):
        from flask import Flask, g
        from services import screener_service as service
        def collect(**kwargs):
            g.financial_errors = [{"symbol": "HPG", "table": "ratio", "period": "year", "reason": "SourceError", "http_status": 503, "source_notice": source_service_notice(maintenance_error())}]
            return {"symbol": "HPG", "eligible": False, "last_price": None, "final_score": None}
        with tempfile.TemporaryDirectory() as tmp, Flask(__name__).test_request_context(), patch.object(service, "CACHE_DIR", Path(tmp)), patch.object(service, "WEB_RESULT_PATH", Path(tmp) / "latest.json"), patch.object(service, "collect_one_symbol", side_effect=collect), patch.object(service, "_enrich_relative_strength", return_value={}):
            result = service.run_web_screener("HPG")
            self.assertEqual(result["data_status"], "unavailable")
            self.assertIn("06:00", " ".join(result["data_warnings"]))
            self.assertFalse(service.WEB_RESULT_PATH.exists())


if __name__ == "__main__":
    unittest.main()
