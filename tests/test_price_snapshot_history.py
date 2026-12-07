import json,os,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from services.session_history import price_window,closed_rows

DATES=["2026-11-19","2026-11-20","2026-11-23","2026-11-25","2026-11-26","2026-11-27","2026-11-30"]

def frame(symbol="SSI",today=False):
    closes=[100+i for i in range(7)] if symbol not in {"VNINDEX","VN30"} else [1000+i*5 for i in range(7)]
    result=pd.DataFrame([{"date":d,"open":c,"high":c,"low":c,"close":c,"volume":1000} for d,c in zip(DATES,closes)])
    if today:result.loc[len(result)]={"date":"2026-12-01","open":999,"high":999,"low":999,"close":999,"volume":1000}
    result.attrs.update(provider="vnstock6:fhsc",price_unit="point" if symbol in {"VNINDEX","VN30"} else "thousand_vnd")
    return result

class FakeMarket:
    def __init__(self):self.calls=[];self.fail=set()
    def get_ohlcv(self,symbol,days=12,interval="1D"):
        self.calls.append(symbol)
        if symbol in self.fail:raise TimeoutError("secret must never appear in response")
        return frame(symbol,today=True)

class PriceSnapshotTests(unittest.TestCase):
    def setUp(self):
        from services.session_history import vn_now as real_now
        self.clocks=[patch('services.session_history.vn_now',side_effect=lambda value=None:real_now(value or '2026-12-01T16:00:00+07:00')),patch('services.price_history_refresh.vn_now',side_effect=lambda value=None:real_now(value or '2026-12-01T16:00:00+07:00'))]
        for clock in self.clocks:clock.start()
        self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{"STOCK_ANALYZE_DB":str(Path(self.tmp.name)/"qa.sqlite"),"NEWS_SCHEDULER_ENABLED":"false","AI_STOCK_MANAGED_RUN":"0","EOD_ENABLED":"false"});self.env.start()
        from app import create_app
        self.app=create_app();self.client=self.app.test_client();self.market=FakeMarket();self.mock=patch("services.price_history_refresh.get_market_data_service",return_value=self.market);self.mock.start()
    def tearDown(self):
        self.mock.stop();self.env.stop();self.tmp.cleanup()
        for clock in reversed(self.clocks):clock.stop()
    def test_add_new_code_prices_without_scores_or_financials(self):
        with patch("fundamental.get_fundamental_summary",side_effect=AssertionError("must not load finance")),patch("services.analysis_service._score_stock",side_effect=AssertionError("must not score price backfill")),patch("ai.sentiment.predictor.SentimentPredictor._load",side_effect=AssertionError("must not load PhoBERT")):
            r=self.client.post("/api/watchlist",json={"symbol":"SSI"});self.assertEqual(r.status_code,201)
            x=self.client.get("/api/watchlist").json["data"][0]
        self.assertEqual(x["latest_snapshot"]["trade_date"],"2026-11-30");self.assertEqual(x["five_day_analysis"]["average_close_5d"],104)
        self.assertAlmostEqual(x["five_day_analysis"]["return_5d"],(106/101-1)*100);self.assertIsNone(x["latest_analysis"]);self.assertIsNone(x["latest_recommendation"]);self.assertEqual(self.market.calls,["VNINDEX","VN30","SSI"])
    def test_price_only_monitor_does_not_invent_watch_signal(self):
        self.client.post("/api/watchlist",json={"symbol":"SSI"})
        result=self.client.get("/api/monitor/SSI/5d").json
        self.assertTrue(result["success"]);self.assertNotIn("system_action",result);self.assertEqual(result["signal_status"],"analysis_required")
        # The aggregate failure/partial path must not invent an action either.
        from services.analysis_service import get_analysis_bundle
        with patch("services.analysis_service.build_technical_bundle",side_effect=TimeoutError()),patch("services.analysis_service._fundamental_summary",return_value=None),patch("services.analysis_service._score_stock",return_value={"final_score":None}),patch("monitoring.five_day_analyzer.analyze_symbol",return_value=result),patch("recommendation.engine.recommend") as signal:
            aggregate=get_analysis_bundle("SSI")
        signal.assert_not_called();self.assertNotIn("system_action",aggregate["monitor"])


    def test_repeat_refresh_upserts_and_db_cache_survives_new_app(self):
        self.client.post("/api/watchlist",json={"symbol":"SSI"})
        from database import get_daily_prices
        n=len(get_daily_prices("SSI",60))
        for _ in range(2):self.client.post("/api/prices/refresh",json={"symbols":["SSI"]})
        self.assertEqual(len(get_daily_prices("SSI",60)),n)
        calls=len(self.market.calls)
        from app import create_app
        self.assertEqual(create_app().test_client().get("/api/watchlist").status_code,200);self.assertEqual(len(self.market.calls),calls)
    def test_source_failure_preserves_saved_prices_and_other_symbols(self):
        self.client.post("/api/watchlist",json={"symbol":"SSI"});self.market.fail={"SSI"}
        self.client.post("/api/prices/refresh",json={"symbols":["SSI","HPG"]})
        r=self.client.get("/api/watchlist").json["data"][0];self.assertFalse(r["price_status"]["success"]);self.assertEqual(r["latest_snapshot"]["close"],106);self.assertNotIn("secret",json.dumps(r))
        from database import get_daily_prices
        self.assertTrue(get_daily_prices("HPG",20))
    def test_average_independent_of_missing_benchmarks(self):
        r=price_window(frame().to_dict("records"));self.assertEqual(r["average_close_5d"],104);self.assertIsNone(r["relative_strength_vnindex"]);self.assertIn("relative_strength_vnindex",r["missing"])
    def test_five_prices_average_but_need_six_for_return(self):
        r=price_window(frame().tail(5).to_dict("records"));self.assertEqual(r["average_close_5d"],104);self.assertIsNone(r["return_5d"]);self.assertEqual(r["available_price_points"],5)
    def test_exact_benchmark_endpoints_not_older_common_window(self):
        b=frame("VNINDEX").iloc[:-1].to_dict("records");r=price_window(frame().to_dict("records"),{"VNINDEX":b});self.assertEqual(r["end_date"],"2026-11-30");self.assertIsNone(r["relative_strength_vnindex"])
    def test_weekend_and_unconfirmed_today(self):
        rows=frame(today=True).to_dict("records")
        r=closed_rows(rows,now="2026-11-29T18:00:00+07:00");self.assertEqual(r[-1]["trade_date"],"2026-11-27")
        r=closed_rows(rows,now="2026-11-30T16:00:00+07:00");self.assertEqual(r[-1]["trade_date"],"2026-11-27")
        rows[-2]["session_status"]="provider_closed";r=closed_rows(rows,now="2026-11-30T16:00:00+07:00");self.assertEqual(r[-1]["trade_date"],"2026-11-30")
    def test_unsorted_duplicate_zero_and_missing(self):
        rows=frame().to_dict("records");r=price_window(list(reversed(rows))+[rows[-1]])
        self.assertEqual(r["average_close_5d"],104);self.assertEqual(r["window_price_points"],6)
        for x in rows:x["close"]=100
        self.assertEqual(price_window(rows)["return_5d"],0)
        self.assertFalse(price_window(rows[-3:])["success"])
    def test_mixed_price_basis_does_not_compute_false_return(self):
        rows=frame().to_dict("records");rows[-1]["adjustment_basis"]="other-provider"
        r=price_window(rows);self.assertIsNone(r["return_5d"]);self.assertIsNone(r["average_close_5d"])
    def test_concurrent_price_requests_reuse_one_fetch(self):
        from concurrent.futures import ThreadPoolExecutor
        from services.price_history_refresh import refresh_symbol
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda _:refresh_symbol("SSI"),range(2)))
        self.assertEqual(self.market.calls,["SSI"])
    def test_source_change_invalidates_price_refresh_cache(self):
        from services.price_history_refresh import refresh_symbol
        refresh_symbol("SSI")
        with patch.dict(os.environ,{"MARKET_DATA_SOURCE":"other"}):refresh_symbol("SSI")
        self.assertEqual(self.market.calls,["SSI","SSI"])
    def test_client_cannot_fabricate_analysis_scores_on_add(self):
        self.client.post("/api/watchlist",json={"symbol":"SSI","snapshot":{"trade_date":"2026-11-30","close":999,"final_score":100}})
        from database import get_latest_scoring_snapshot,get_latest_daily_price
        self.assertIsNone(get_latest_scoring_snapshot("SSI"));self.assertEqual(get_latest_daily_price("SSI")["close"],106)

    def bundle(self):
        from services.analysis_service import build_technical_bundle
        rows=frame().to_dict("records")
        return {"success":True,"symbol":"SSI","technical":{"last_date":"2026-11-30","last_price":106,"price_unit":"thousand_vnd","market_source":"vnstock6:fhsc","indicators":{"rsi":50}},"chart":rows,"errors":{},"scoring":{"available":True,"final_score":65,"grade":"B","scoring_mode":"GENERIC","scoring_profile_version":"generic-v2","components":{"technical":{"score":50},"fundamental":{"score":65}}}}
    def test_real_analysis_saves_only_actual_date_and_preserves_revisions(self):
        from services.analysis_snapshot_service import persist_analysis_bundle
        from database import get_analysis_revisions,get_daily_prices,get_latest_recommendation
        b=self.bundle();self.assertTrue(persist_analysis_bundle(b)["saved"]);self.assertEqual(get_latest_recommendation("SSI")["analysis_date"],"2026-11-30")
        b["scoring"]["final_score"]=70;persist_analysis_bundle(b)
        c=sqlite3.connect(os.environ["STOCK_ANALYZE_DB"])
        self.assertEqual(c.execute("select count(distinct trade_date) from scoring_snapshots where symbol='SSI'").fetchone()[0],1)
        self.assertEqual(c.execute("select min(trade_date) from scoring_snapshots where symbol='SSI'").fetchone()[0],"2026-11-30");c.close()
        history=get_analysis_revisions("SSI");scores=[x["payload"]["final_score"] for x in history if x["kind"]=="scoring"]
        self.assertIn(65,scores);self.assertIn(70,scores);self.assertEqual(len(get_daily_prices("SSI",60)),7)
    def test_incomplete_finance_does_not_overwrite_valid_score(self):
        from services.analysis_snapshot_service import persist_analysis_bundle
        from database import get_latest_scoring_snapshot
        b=self.bundle();self.assertTrue(persist_analysis_bundle(b)["saved"])
        b["errors"]={"fundamental":"balance (year): NetworkError"};b["scoring"]["final_score"]=20
        result=persist_analysis_bundle(b);self.assertFalse(result["saved"]);self.assertEqual(result["reason"],"analysis_incomplete");self.assertEqual(get_latest_scoring_snapshot("SSI")["final_score"],65)

    def test_history_exposes_legacy_snapshots_without_changing_dates(self):
        from database import upsert_scoring_snapshot,get_analysis_revisions
        upsert_scoring_snapshot({"symbol":"SSI","trade_date":"2026-09-08","final_score":81,"captured_at":"2026-09-09T10:00:00+07:00"})
        c=sqlite3.connect(os.environ["STOCK_ANALYZE_DB"]);c.execute("delete from analysis_revisions");c.commit();c.close()
        history=get_analysis_revisions("SSI");self.assertEqual(history[0]["trade_date"],"2026-09-08");self.assertEqual(history[0]["payload"]["final_score"],81)

    def test_technical_only_does_not_create_final_score(self):
        from services.analysis_snapshot_service import persist_analysis_bundle
        b=self.bundle();b["scoring"]["final_score"]=None;self.assertFalse(persist_analysis_bundle(b)["saved"])
        from database import get_latest_scoring_snapshot
        self.assertIsNone(get_latest_scoring_snapshot("SSI"))
    def test_no_same_day_unconfirmed_score(self):
        from services.analysis_snapshot_service import persist_analysis_bundle
        b=self.bundle();b["technical"]["last_date"]=pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").date().isoformat();self.assertFalse(persist_analysis_bundle(b)["saved"])
    def test_automatic_route_saves_full_analysis_and_history_endpoint(self):
        b=self.bundle()
        with patch("services.symbol_validation_service.validate_analysis_symbol",return_value={"valid":True,"symbol":"SSI"}),patch("services.analysis_service.get_analysis_bundle",return_value=b):
            r=self.client.get("/api/analysis-data/SSI?chart_days=90")
        self.assertTrue(r.json["snapshot_persistence"]["saved"]);self.assertTrue(self.client.get("/api/monitor/SSI/analysis-history").json["data"])

if __name__=="__main__":unittest.main()
