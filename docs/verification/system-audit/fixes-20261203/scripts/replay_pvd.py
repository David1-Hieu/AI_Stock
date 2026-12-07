import sys,os,json,copy,sqlite3
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT=Path('D:\\Graduate project\\Graduate project');sys.path.insert(0,str(ROOT));os.chdir(ROOT);OUT=ROOT/'docs/verification/system-audit/fixes-20261203';os.environ.update(STOCK_ANALYZE_DB=str(OUT/'edge.sqlite'),AI_STOCK_MANAGED_RUN='0',NEWS_SCHEDULER_ENABLED='false',EOD_ENABLED='true')
with sqlite3.connect(OUT/'qa.sqlite') as c,sqlite3.connect(OUT/'edge.sqlite') as d:c.backup(d)
import fundamental
from app import create_app
from services.valuation_ttm_display import evidence_records
from services.analysis_jobs import connection,encode,now
fixture=json.loads((ROOT/'tests/fixtures/pvd_finance_replay.json').read_text(encoding='utf-8'));calls=[]
def load(symbol,table,period,lang='vi'):
 calls.append([symbol,table,period]);f=fixture['frames'][table+':'+period];df=pd.DataFrame(f['rows']);df.attrs.update(f['attrs']);return df
records=[r for r in copy.deepcopy(evidence_records()) if r['symbol']=='PVD'];OUT.joinpath('fixtures/pvd-reviewed-inputs.json').write_text(encode(records),encoding='utf-8')
with patch('services.price_history_refresh.refresh_universe',return_value={}),patch.object(fundamental,'_FINANCE_TABLE_CACHE',{}),patch.object(fundamental,'_service_load_finance_table',side_effect=load),patch('services.valuation_statement_inputs.collect_valuation_inputs',return_value=records),patch('services.symbol_validation_service.validate_analysis_symbol',return_value={'valid':True,'symbol':'PVD','is_bank':False}),patch('services.analysis_service.build_technical_bundle',return_value=(fixture['technical'],fixture['chart'])):
 response=create_app().test_client().get('/api/analysis-data/PVD?chart_days=90');b=response.json;assert response.status_code==200
f=b['fundamental'];d=f['quarterly_valuation_ratios'][0]['display_valuation'];assert abs(d['eps_ttm']['value']-975.4242317055515)<1e-7;assert abs(d['pe']['value']-16.60815824892307)<1e-9;assert abs(d['pb']['value']-.8744448053324632)<1e-9;assert f['revenue_yoy']==25.01 and f['profit_yoy']==-70.5
OUT.joinpath('api/pvd-historical-replay.json').write_text(encode(b),encoding='utf-8');OUT.joinpath('api/pvd-replay-trace.json').write_text(encode({'kind':'replay previously captured FHSC frames plus reviewed official inputs; not new HTTP','request':'GET /api/analysis-data/PVD?chart_days=90','status':response.status_code,'gateway_calls':calls,'valuation':d,'revenue_yoy':f['revenue_yoy'],'profit_yoy':f['profit_yoy']}),encoding='utf-8')
# Add a named QA result to render the actual persisted-job UI, not an intercepted legacy endpoint.
os.environ['STOCK_ANALYZE_DB']=str(OUT/'qa.sqlite')
with connection() as c:
 c.execute("INSERT OR REPLACE INTO analysis_jobs(id,cache_key,symbol,params_json,state,technical_state,financial_state,technical_json,result_json,errors_json,price_date,financial_periods_json,created_at,started_at,finished_at,revision) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",('audit-pvd-20261120','audit-historical-pvd','PVD',encode({'chart_days':90}),'complete','complete','complete',encode({'symbol':'PVD','technical':b['technical'],'chart':b['chart']}),encode(b),'{}','2026-11-20','["2026-Q3"]',now(),now(),now(),1))
print('PVD replay PASS',response.status_code,d['eps_ttm']['value'],d['pe']['value'],d['pb']['value'],f['revenue_yoy'],f['profit_yoy'])
