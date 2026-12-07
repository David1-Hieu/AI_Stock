import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd
from flask import Flask
from services import symbol_validation_service as svc
from services.source_diagnostics import network_failure_details


class NetworkError(Exception):
    def __init__(self, message, status=None):
        self.message = message
        self.http_status = status
        super().__init__(message)


class ProfileRetryTests(unittest.TestCase):
    def setUp(self):
        svc._fhsc_symbol_exists.cache_clear()
        self.info = Mock()
        self.company = Mock(return_value=SimpleNamespace(info=self.info))
        self.reference = Mock(return_value=SimpleNamespace(company=self.company))
        self.sdk = patch.dict(sys.modules, {'vnstock': SimpleNamespace(Reference=self.reference)})
        self.sdk.start()
        self.sleep = patch.object(svc.time, 'sleep')
        self.pause = self.sleep.start()

    def tearDown(self):
        self.sleep.stop()
        self.sdk.stop()
        svc._fhsc_symbol_exists.cache_clear()

    def test_transient_network_then_success_uses_same_company_once_and_caches_success(self):
        self.info.side_effect = [NetworkError('Lỗi kết nối: ConnectError'), pd.DataFrame({'symbol': ['ACB']})]
        self.assertTrue(svc._fhsc_symbol_exists('ACB'))
        self.assertTrue(svc._fhsc_symbol_exists('ACB'))
        self.assertEqual(self.info.call_count, 2)
        self.reference.assert_called_once_with('fhsc')
        self.company.assert_called_once_with('ACB')
        self.pause.assert_called_once_with(2.0)

    def test_two_failures_stop_and_next_manual_attempt_is_not_cached(self):
        self.info.side_effect = [NetworkError('Hết thời gian chờ: ReadTimeout'), NetworkError('Hết thời gian chờ: ReadTimeout'), pd.DataFrame({'symbol': ['ACB']})]
        with self.assertRaises(NetworkError):svc._fhsc_symbol_exists('ACB')
        self.assertEqual(self.info.call_count, 2)
        self.assertTrue(svc._fhsc_symbol_exists('ACB'))
        self.assertEqual(self.info.call_count, 3)

    def test_tls_or_real_http_status_is_not_retried(self):
        for failure in [NetworkError('TLS certificate refused'), NetworkError('network', 503), NetworkError('network', 429), NetworkError('network', 401), NetworkError('network', 403), ValueError('not network')]:
            with self.subTest(error=type(failure).__name__, status=getattr(failure, 'http_status', None)):
                self.info.reset_mock();self.pause.reset_mock();self.info.side_effect = failure
                with self.assertRaises(type(failure)):svc._fhsc_symbol_exists('ACB')
                self.assertEqual(self.info.call_count, 1);self.pause.assert_not_called()

    def test_failure_evidence_is_allowlisted_and_retains_attempt_count_in_flask(self):
        failure = NetworkError('Lỗi kết nối: ConnectError https://private.invalid?token=private-secret')
        self.info.side_effect = failure
        unsupported = type('UnsupportedError', (Exception,), {})('unsupported')
        with Flask(__name__).test_request_context(), patch.dict(os.environ, {'MARKET_DATA_SOURCE':'fhsc'}), patch.object(svc, '_get_listed_symbols', side_effect=unsupported):
            with self.assertLogs(svc.__name__, level='WARNING') as logs:result = svc.validate_analysis_symbol('ACB')
        self.assertIsNone(result['exists']);self.assertEqual(result['reason'], 'REFERENCE_UNAVAILABLE')
        self.assertIsNone(result['upstream_status']);self.assertEqual(result['source_diagnostics']['attempts'], 2)
        self.assertEqual(result['source_diagnostics']['transport_error'], 'ConnectError')
        self.assertNotIn('private-secret', str(result) + str(logs.output))
        self.assertNotIn('private.invalid', str(result) + str(logs.output))

    def test_suppressed_transport_class_and_unknown_are_not_guessed(self):
        detail = network_failure_details(NetworkError('Hết thời gian chờ: ConnectTimeout'))
        self.assertEqual(detail['network_kind'], 'timeout');self.assertEqual(detail['transport_error'], 'ConnectTimeout')
        detail = network_failure_details(NetworkError('arbitrary text'))
        self.assertEqual(detail['network_kind'], 'unclassified');self.assertIsNone(detail['transport_error'])

    def test_cyclic_causes_are_bounded(self):
        first = NetworkError('arbitrary');second = RuntimeError('private')
        first.__cause__ = second;second.__cause__ = first
        self.assertEqual(network_failure_details(first)['exception_chain'], ['NetworkError', 'RuntimeError'])


if __name__ == '__main__':unittest.main()
