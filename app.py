"""Flask entrypoint for Stock_analyze v3 staged upgrade.

The original analytics/AI APIs remain in ``ai_routes.py``.  This file only
registers the new multi-page UI and feature APIs so the existing technical,
fundamental, reporter and Ollama modules can continue to work unchanged.
"""
from __future__ import annotations

import os
import sys
import time
import uuid
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

from flask import Flask,request,jsonify,g

from ai_routes import register_ai_routes
from database import init_db
from routes.features import features_bp
from routes.pages import pages_bp


def create_app(*, start_background=False) -> Flask:
    app = Flask(__name__)
    from services.runtime_checks import stock_runtime_error
    runtime_error=stock_runtime_error()
    if runtime_error:app.logger.warning("Stock runtime incompatible: %s",runtime_error["versions"])
    app.secret_key = os.getenv("STOCK_ANALYZE_SECRET_KEY", "dev-secret-key-change-me")

    @app.before_request
    def begin_request_trace():
        g.request_id=uuid.uuid4().hex[:12]
        g.request_started=time.perf_counter()

    @app.after_request
    def end_request_trace(response):
        response.headers['X-Request-ID']=g.request_id
        if request.path.startswith(('/api/analysis-data/','/api/screener/','/api/raw-analysis/','/api/analysis-jobs')):
            app.logger.info('stock_request id=%s pid=%s method=%s path=%s status=%s seconds=%.3f',g.request_id,os.getpid(),request.method,request.path,response.status_code,time.perf_counter()-g.request_started)
        return response

    @app.get('/api/diagnostics/runtime')
    def runtime_diagnostics():
        if request.remote_addr not in {'127.0.0.1','::1'}:return jsonify(error='Local diagnostics only'),403
        from importlib.metadata import version,PackageNotFoundError
        versions={}
        for name in ('vnstock','vnstock-oapi'):
            try:versions[name]=version(name)
            except PackageNotFoundError:versions[name]=None
        sdk=sys.modules.get('vnstock')
        return jsonify(pid=os.getpid(),parent_pid=os.getppid(),python=sys.executable,prefix=sys.prefix,cwd=os.getcwd(),repo=str(Path(__file__).resolve().parent),versions=versions,
                       imported_vnstock={'version':getattr(sdk,'__version__',None),'file':getattr(sdk,'__file__',None)},request_id=g.request_id)

    init_db()
    register_ai_routes(app)
    app.register_blueprint(features_bp)
    app.register_blueprint(pages_bp)
    from routes.analysis_jobs import analysis_jobs_bp
    app.register_blueprint(analysis_jobs_bp)
    from routes.intelligence import intelligence_bp
    app.register_blueprint(intelligence_bp)
    if start_background:
        from services.analysis_jobs import start_worker
        app.extensions["analysis_worker"] = start_worker(app)
        from services.exchange_eod_scheduler import start_exchange_eod
        app.extensions["exchange_eod"] = start_exchange_eod()
        from services.news_scheduler import start_news_scheduler
        app.extensions["news_scheduler"] = start_news_scheduler()
    return app


app = create_app(start_background=os.getenv("AI_STOCK_MANAGED_RUN") == "1")


if __name__ == "__main__":
    os.environ["AI_STOCK_MANAGED_RUN"] = "1"
    if os.getenv("WERKZEUG_RUN_MAIN") == "true":
        from services.news_scheduler import start_news_scheduler
        start_news_scheduler()
    app.run(debug=True)
