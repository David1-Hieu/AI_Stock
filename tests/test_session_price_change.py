import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from services.session_price_change import session_price_change

class SessionPriceChangeTests(unittest.TestCase):
    def frame(self,previous=19.55,current=19.6,opening=19.6):
        return pd.DataFrame([{"date":"2026-11-27","open":19.5,"high":20.5,"low":19,"close":previous,"volume":100},
                             {"date":"2026-11-30","open":opening,"high":20.5,"low":19,"close":current,"volume":100}])
    def calculate(self,df,**kwargs):return session_price_change(df,symbol="ACB",price_unit="thousand_vnd",**kwargs)
    def test_friday_to_monday_increase(self):
        r=self.calculate(self.frame());self.assertTrue(r["available"]);self.assertEqual(r["previous_date"],"2026-11-27");self.assertEqual(r["direction"],"up");self.assertEqual(r["delta_vnd"],50);self.assertAlmostEqual(r["delta_pct"],.2557544757033248)
    def test_red_candle_can_have_positive_session_change(self):
        df=self.frame(opening=20);self.assertLess(df.iloc[-1].close,df.iloc[-1].open);self.assertEqual(self.calculate(df)["direction"],"up")
    def test_flat_is_zero_not_missing(self):
        r=self.calculate(self.frame(current=19.55));self.assertTrue(r["available"]);self.assertEqual(r["delta"],0);self.assertEqual(r["delta_pct"],0);self.assertEqual(r["direction"],"flat")
    def test_negative_change(self):
        r=self.calculate(self.frame(current=19.45));self.assertEqual(r["direction"],"down");self.assertEqual(r["delta_vnd"],-100)
    def test_missing_previous_is_null(self):
        r=self.calculate(self.frame().tail(1));self.assertFalse(r["available"]);self.assertIsNone(r["delta"]);self.assertIsNone(r["direction"]);self.assertEqual(r["reason"],"previous_session_missing")
    def test_timezone_sort_and_duplicate_session(self):
        df=pd.DataFrame([{"date":"2026-11-30T08:00:00Z","close":19.6},{"date":"2026-11-27T00:00:00Z","close":19.55},{"date":"2026-11-30T02:00:00Z","close":19.5}])
        r=self.calculate(df);self.assertEqual(r["date"],"2026-11-30");self.assertEqual(r["previous_date"],"2026-11-27");self.assertEqual(r["close"],19.6);self.assertEqual(r["delta_vnd"],50)
    def test_stale_latest_keeps_its_actual_date(self):
        df=self.frame();df["date"]=["2026-11-26","2026-11-27"];r=self.calculate(df);self.assertEqual(r["date"],"2026-11-27");self.assertEqual(r["previous_date"],"2026-11-26")
    def test_units_are_explicit(self):
        df=self.frame(previous=19550,current=19600);r=session_price_change(df,symbol="ACB",price_unit="vnd");self.assertEqual(r["delta_vnd"],50)
        r=session_price_change(df,symbol="ACB",price_unit="unknown");self.assertFalse(r["available"]);self.assertIsNone(r["delta_vnd"])
    def test_invalid_previous_close_cannot_divide_by_zero(self):
        for value in [0,float("inf"),float("nan")]:
            r=self.calculate(self.frame(previous=value));self.assertFalse(r["available"]);self.assertIsNone(r["delta_pct"])
    def test_positive_change_and_bearish_ema_are_independent(self):
        import technical
        from services.analysis_service import build_technical_bundle
        dates=pd.bdate_range(end="2026-11-30",periods=520);prices=np.linspace(50,20,520);prices[-2:]=[19.55,19.6]
        df=pd.DataFrame({"date":dates,"open":prices,"high":prices+.2,"low":prices-.2,"close":prices,"volume":1000});df.attrs.update(provider="vnstock6:fhsc",price_unit="thousand_vnd")
        with patch.object(technical,"load_ohlcv",return_value=df) as fetch:
            summary,chart=build_technical_bundle("ACB")
        fetch.assert_called_once();self.assertEqual(summary["trend"],"GIẢM");self.assertEqual(summary["session_change"]["direction"],"up");self.assertEqual(summary["last_date"],summary["session_change"]["date"])

if __name__=="__main__":unittest.main()
