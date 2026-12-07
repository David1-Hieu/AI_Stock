import copy,json,os,sqlite3,tempfile,threading,time,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from services import analysis_jobs as jobs

class AnalysisJobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"jobs.sqlite"
        self.env=patch.dict(os.environ,{"STOCK_ANALYZE_DB":str(self.path),"NEWS_SCHEDULER_ENABLED":"false","AI_STOCK_MANAGED_RUN":"0"});self.env.start()
        from app import create_app
        self.app=create_app();self.client=self.app.test_client();self.release=threading.Event();self.release.set();self.calls=[]
        self.technical={"symbol":"HPG","last_date":"2026-11-30","last_price":20.05,"market_source":"vnstock6:fhsc","price_unit":"thousand_vnd","indicators":{"rsi":50},"trend":"GIẢM"}
        self.chart=[{"date":"2026-11-30","open":20,"high":21,"low":19,"close":20.05,"volume":100}]
        self.full_override=None
        def tech(symbol,chart_days=90):
            self.calls.append(("technical",symbol,chart_days));return {**self.technical,"symbol":symbol},copy.deepcopy(self.chart)
        def full(symbol,chart_days=90,technical_bundle=None):
            self.calls.append(("full",symbol,chart_days));self.assertIsNotNone(technical_bundle);self.release.wait(4)
            result={"success":True,"symbol":symbol,"technical":technical_bundle[0],"chart":technical_bundle[1],"fundamental":{"ratios":[{"year":"2025","pe":15}],"income":[{"period":"2026-Q3"}]},"scoring":{"final_score":65.12},"errors":{}}
            if self.full_override:result.update(copy.deepcopy(self.full_override))
            return result
        self.patches=[patch("services.symbol_validation_service.validate_analysis_symbol",side_effect=lambda s:{"valid":True,"symbol":s}),patch("services.analysis_service.build_technical_bundle",side_effect=tech),patch("services.analysis_service.get_analysis_bundle",side_effect=full),patch("services.analysis_snapshot_service.persist_analysis_bundle",return_value={"saved":True})]
        for p in self.patches:p.start()
    def tearDown(self):
        self.release.set();jobs.stop_workers()
        for p in reversed(self.patches):p.stop()
        self.env.stop();self.tmp.cleanup()
    def submit(self,symbol="HPG",**kw):return self.client.post('/api/analysis-jobs',json={"symbol":symbol,**kw})
    def wait(self,job_id,states=("complete","partial","failed","interrupted")):
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            view=jobs.read_job(job_id,path=self.path)
            if view["job"]["state"] in states:return view
            time.sleep(.015)
        self.fail(str(view))
    def test_accepts_entire_work_early_without_any_frontend_callback(self):
        self.release.clear();start=time.perf_counter();response=self.submit();self.assertEqual(response.status_code,202);self.assertLess(time.perf_counter()-start,1.5)
        job_id=response.json['job']['id'];self.assertEqual(response.json['job']['request_id'],response.headers['X-Request-ID'])
        deadline=time.monotonic()+2
        while time.monotonic()<deadline and not any(x[0]=='full' for x in self.calls):time.sleep(.01)
        self.assertEqual(self.calls,[("technical","HPG",90),("full","HPG",90)])
        view=jobs.read_job(job_id,path=self.path);self.assertIsNotNone(view['technical_result']);self.assertEqual(view['job']['financial_state'],'running')
        self.release.set();self.assertEqual(self.wait(job_id)['result']['scoring']['final_score'],65.12)
    def test_analyze_retries_legacy_failed_but_get_only_restores(self):
        first,_=jobs.register('PVD',path=self.path)
        with jobs.connection(self.path) as c:c.execute("UPDATE analysis_jobs SET state='failed',errors_json=? WHERE id=?",(jobs.encode({'reason':'REFERENCE_UNAVAILABLE','validation':'old error'}),first))
        self.assertEqual(self.client.get('/api/analysis-state/PVD').json['job']['id'],first)
        self.assertEqual(self.calls,[])
        second=self.submit('PVD').json['job']['id'];self.assertNotEqual(first,second)
        self.assertEqual(self.wait(second)['job']['state'],'complete')

    def test_network_failure_then_retry_calls_validation_again_in_same_app(self):
        from services import symbol_validation_service as svc
        self.patches[0].stop()
        NetworkError=type('NetworkError',(Exception,),{})
        with patch.object(svc,'_symbols_for_validation',side_effect=[NetworkError('private'),frozenset({'PVD'})]) as source,patch.object(svc,'_get_bank_symbols',return_value=frozenset()):
            first=self.submit('PVD').json['job']['id'];v=self.wait(first)
            self.assertEqual(v['job']['state'],'failed');self.assertIsNone(v['job']['errors']['upstream_status'])
            for _ in range(3):self.client.get('/api/analysis-state/PVD')
            self.assertEqual(source.call_count,1)
            second=self.submit('PVD').json['job']['id'];self.assertNotEqual(first,second)
            self.assertEqual(self.wait(second)['job']['state'],'complete');self.assertEqual(source.call_count,2)
            self.assertEqual([x[0] for x in self.calls],['technical','full'])
        self.patches[0].start()

    def test_two_tabs_and_repeated_presses_share_the_active_job(self):
        self.release.clear()
        def post(_):
            with self.app.test_client() as c:return c.post('/api/analysis-jobs',json={'symbol':'HPG','refresh':True}).json['job']['id']
        with ThreadPoolExecutor(max_workers=4) as pool:ids=list(pool.map(post,range(6)))
        self.assertEqual(len(set(ids)),1);self.release.set();self.wait(ids[0]);self.assertEqual(len(self.calls),2)
    def test_reading_progress_and_restoring_complete_never_reanalyzes(self):
        job=self.submit().json['job']['id'];self.wait(job);before=list(self.calls)
        for _ in range(8):
            r=self.client.get('/api/analysis-state/HPG?chart_days=90').json;self.assertEqual(r['job']['id'],job)
            self.assertTrue(self.client.get('/api/analysis-jobs/'+job+'?revision='+str(r['job']['revision'])).json['unchanged'])
        self.assertEqual(self.submit().json['job']['id'],job);self.assertEqual(self.calls,before)
    def test_refresh_is_explicit_and_keeps_previous_good_result(self):
        first=self.submit().json['job']['id'];self.wait(first);self.release.clear();second=self.submit(refresh=True).json['job']['id'];self.assertNotEqual(first,second)
        view=jobs.read_job(second,path=self.path);self.assertEqual(view['last_success']['job_id'],first);self.release.set();self.wait(second)
    def test_failed_refresh_does_not_replace_good_finance_with_null(self):
        first=self.submit().json['job']['id'];self.wait(first);self.full_override={'fundamental':None,'scoring':{'final_score':None},'errors':{'fundamental':'FHSC HTTP503'}}
        second=self.submit(refresh=True).json['job']['id'];view=self.wait(second);self.assertEqual(view['job']['state'],'partial');self.assertEqual(view['last_success']['job_id'],first);self.assertEqual(view['last_success']['result']['fundamental']['ratios'][0]['pe'],15)
        self.assertIsNotNone(view['technical_result']);self.assertEqual(view['job']['technical_state'],'complete');self.assertEqual(view['job']['financial_state'],'failed')
    def test_hpg_acb_and_chart_parameters_are_isolated_and_serialized(self):
        self.release.clear();h=self.submit().json['job']['id'];a=self.submit('ACB').json['job']['id'];p=self.submit(chart_days=60).json['job']['id'];self.assertEqual(len({h,a,p}),3)
        time.sleep(.1);self.assertEqual(sum(x[0]=='full' for x in self.calls),1);self.release.set()
        for job,symbol,days in [(h,'HPG',90),(a,'ACB',90),(p,'HPG',60)]:
            view=self.wait(job);self.assertEqual(view['result']['symbol'],symbol);self.assertEqual(view['job']['params']['chart_days'],days)
        self.assertEqual(len(self.calls),6)
    def test_missing_score_cannot_replace_last_good_result(self):
        first=self.submit().json['job']['id'];self.wait(first)
        self.full_override={'scoring':{'available':False,'final_score':None}}
        second=self.submit(refresh=True).json['job']['id'];view=self.wait(second)
        self.assertEqual(view['job']['state'],'partial');self.assertEqual(view['last_success']['job_id'],first);self.assertIn('scoring',view['job']['errors'])

    def test_worker_exception_preserves_price_and_ends_the_job(self):
        self.patches[2].stop();self.patches[2]=patch('services.analysis_service.get_analysis_bundle',side_effect=TimeoutError('do not expose credentials'));self.patches[2].start()
        view=self.wait(self.submit().json['job']['id']);self.assertEqual(view['job']['state'],'partial');self.assertIsNotNone(view['technical_result']);self.assertNotIn('credentials',json.dumps(view))
    def test_validation_source_failure_is_saved_with_upstream_status(self):
        self.patches[0].stop();self.patches[0]=patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':False,'message':'Nguồn503','reason':'REFERENCE_UNAVAILABLE','upstream_status':503});self.patches[0].start()
        view=self.wait(self.submit().json['job']['id']);self.assertEqual(view['job']['state'],'failed');self.assertEqual(view['job']['errors']['upstream_status'],503);self.assertEqual(self.calls,[])
    def test_real_restart_recovery_requires_exclusive_worker_lock(self):
        job,_=jobs.register('HPG',path=self.path)
        with jobs.connection(self.path) as c:c.execute("UPDATE analysis_jobs SET state='running',technical_state='complete',financial_state='running',owner='dead-process',technical_json=? WHERE id=?",(jobs.encode({'symbol':'HPG','technical':self.technical,'chart':self.chart}),job))
        jobs.start_worker(self.app,self.path);view=self.wait(job);self.assertEqual(view['job']['state'],'interrupted');self.assertIsNotNone(view['technical_result']);self.assertEqual(self.calls,[])
    def test_status_read_recovers_dead_owner_without_starting_source_work(self):
        job,_=jobs.register('HPG',path=self.path)
        with jobs.connection(self.path) as c:c.execute("UPDATE analysis_jobs SET state='running',technical_state='complete',financial_state='running',owner='dead-process' WHERE id=?",(job,))
        view=self.client.get('/api/analysis-jobs/'+job).json
        self.assertEqual(view['job']['state'],'interrupted');self.assertEqual(self.calls,[])

    def test_queue_after_restart_is_not_misreported_as_interrupted(self):
        job,_=jobs.register('HPG',path=self.path);jobs.start_worker(self.app,self.path);self.assertEqual(self.wait(job)['job']['state'],'complete')
    def test_existing_live_owner_is_not_interrupted(self):
        self.release.clear();job=self.submit().json['job']['id'];deadline=time.monotonic()+2
        while time.monotonic()<deadline and jobs.read_job(job,path=self.path)['job']['state']!='running':time.sleep(.01)
        follower=jobs.AnalysisWorker(self.app,self.path).start()
        try:time.sleep(.1);self.assertEqual(jobs.read_job(job,path=self.path)['job']['state'],'running')
        finally:follower.stop();self.release.set();self.wait(job)
    def test_completed_job_survives_a_new_app_instance(self):
        job=self.submit().json['job']['id'];self.wait(job);from app import create_app
        view=create_app().test_client().get('/api/analysis-state/HPG').json;self.assertEqual(view['last_success']['job_id'],job);self.assertEqual(len(self.calls),2)
    def test_recent_and_period_metadata(self):
        job=self.submit().json['job']['id'];self.wait(job);row=self.client.get('/api/analysis-jobs/recent').json['data'][0];self.assertEqual(row['symbol'],'HPG');self.assertIn('2026-Q3',row['financial_periods']);self.assertIn('2025',row['financial_periods'])
    def test_fresh_job_bypasses_old_ram_but_shares_gateway_request_cache(self):
        import fundamental,pandas as pd
        from flask import g
        from unittest.mock import Mock
        cache={("HPG","ratio","year","vi","fhsc"):pd.DataFrame([{"year":2025,"pe":999}])}
        provider=Mock();provider.return_value.equity.return_value.ratio.return_value=pd.DataFrame([{"year":2025,"pe":15}])
        with patch.dict(os.environ,{"FUNDAMENTAL_DATA_SOURCE":"fhsc"}),patch.object(fundamental,"_FINANCE_TABLE_CACHE",cache),patch('vnstock.Fundamental',provider),self.app.test_request_context('/'):
            g.force_finance_refresh=True
            first=fundamental._load_finance_table('HPG','ratio','year');second=fundamental._load_finance_table('HPG','ratio','year')
            self.assertEqual(first.iloc[0]['pe'],15);self.assertEqual(second.iloc[0]['pe'],15);self.assertEqual(provider.return_value.equity.return_value.ratio.call_count,1)
    def test_legacy_ram_cache_contract_remains_unchanged(self):
        import fundamental,pandas as pd
        cache={("HPG","ratio","year","vi","fhsc"):pd.DataFrame([{"year":2025,"pe":999}])}
        with patch.dict(os.environ,{"FUNDAMENTAL_DATA_SOURCE":"fhsc"}),patch.object(fundamental,"_FINANCE_TABLE_CACHE",cache),patch.object(fundamental,'_service_load_finance_table') as source,self.app.test_request_context('/'):
            self.assertEqual(fundamental._load_finance_table('HPG','ratio','year').iloc[0]['pe'],999);source.assert_not_called()

    def test_parameter_validation_and_unknown_job(self):
        self.assertEqual(self.submit('bad code').status_code,400);self.assertEqual(self.submit(chart_days='bad').status_code,400);self.assertEqual(self.client.get('/api/analysis-jobs/no-such-job').status_code,404)
    def test_worker_uses_request_flask_cache_context(self):
        self.patches[2].stop()
        def full(symbol,chart_days=90,technical_bundle=None):
            from flask import has_request_context,g
            self.assertTrue(has_request_context());self.assertTrue(g.analysis_job_id);self.assertTrue(g.force_finance_refresh)
            from database import get_db_path
            self.assertEqual(get_db_path(),self.path)
            return {'success':True,'symbol':symbol,'technical':technical_bundle[0],'chart':technical_bundle[1],'fundamental':{'ratios':[{'year':'2025'}]},'scoring':{'final_score':65},'errors':{}}
        self.patches[2]=patch('services.analysis_service.get_analysis_bundle',side_effect=full);self.patches[2].start();self.assertEqual(self.wait(self.submit().json['job']['id'])['job']['state'],'complete')

if __name__=='__main__':unittest.main()
