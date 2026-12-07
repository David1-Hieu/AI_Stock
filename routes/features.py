from __future__ import annotations

import re
import os
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from agent.chatbot import ask as ask_chatbot
from database import (
    add_watchlist,
    get_holdings,
    get_latest_recommendation,
    get_latest_market_snapshot_v2,
    get_scoring_snapshot_as_of,
    get_analysis_revisions,
    get_monitor_history_v2,
    get_watchlist,
    list_recommendations,
    remove_holding,
    remove_watchlist,
    upsert_holding,
    upsert_analysis_snapshot_v2,
)
from monitoring.data_helpers import latest_screening_rows
from monitoring.five_day_analyzer import analyze_symbol
from monitoring.run_eod import run_once
from recommendation.engine import recommend
from services.watchlist_bootstrap_service import bootstrap_watchlist_symbol
from services.screener_service import latest_web_screener, run_web_screener

features_bp = Blueprint("features", __name__)
@features_bp.before_request
def check_stock_runtime():
    # Saved pages/results and sentiment remain usable even with a broken stock
    # SDK. Never turn a local TypeError into a misleading FHSC outage.
    if request.path.startswith('/api/analysis-data/') or request.path=='/api/screener/run':
        from services.runtime_checks import stock_runtime_error
        error=stock_runtime_error()
        if error:return jsonify(error),503

SYMBOL_RE = re.compile(r"^[A-Z0-9._-]{1,12}$")


def _symbol(value: Any) -> str:
    symbol = str(value or "").upper().strip()
    if not SYMBOL_RE.match(symbol):
        raise ValueError("Mã cổ phiếu không hợp lệ")
    return symbol


@features_bp.get("/api/watchlist")
def api_watchlist_get():
    items = get_watchlist()
    from services.price_history_refresh import refresh_universe
    sync = {} if os.getenv("EOD_ENABLED","false").lower() in ("true","1") else refresh_universe([item["symbol"] for item in items])
    enriched = []
    for item in items:
        symbol = item["symbol"]
        try:
            five_day = analyze_symbol(symbol, sessions=5)
        except Exception:
            five_day = {"success":False,"missing":{"prices":"Không đọc được lịch sử giá mã này"}}
        snap = get_latest_market_snapshot_v2(symbol)
        enriched.append({
            **item,
            "latest_snapshot": snap,
            "latest_analysis": get_scoring_snapshot_as_of(symbol,end_date=(snap or {}).get("trade_date")) if snap else None,
            "price_status": sync.get(symbol),
            "latest_recommendation": get_latest_recommendation(symbol),
            # Price windows are derived from OHLCV, not analysis snapshots.
            "five_day_analysis": five_day,
        })
    return jsonify({"success": True, "data": enriched})


@features_bp.post("/api/watchlist")
def api_watchlist_add():
    body = request.get_json(silent=True) or {}
    try:
        symbol = _symbol(body.get("symbol"))
        item = add_watchlist(symbol, str(body.get("note") or ""))

        # All entry points initialize the same price-only history. Analysis scores
        # are now saved by the successful backend analysis, not trusted from JS.
        bootstrap = {"success":True,"queued":True,"message":"Đã đăng ký cập nhật cuối phiên ở backend"} if os.getenv("EOD_ENABLED","false").lower() in ("true","1") else bootstrap_watchlist_symbol(symbol)
        saved_snapshot = get_latest_market_snapshot_v2(symbol)
        return jsonify({
            "success": True,
            "data": item,
            "snapshot": saved_snapshot,
            "bootstrap": bootstrap,
        }), 201
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.delete("/api/watchlist/<symbol>")
def api_watchlist_delete(symbol: str):
    try:
        removed = remove_watchlist(_symbol(symbol))
        return jsonify({"success": removed})
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.get("/api/portfolio")
def api_portfolio_get():
    data = []
    holdings = get_holdings()
    from services.price_history_refresh import refresh_universe
    sync = {} if os.getenv("EOD_ENABLED","false").lower() in ("true","1") else refresh_universe([row["symbol"] for row in holdings])
    for row in holdings:
        snap = get_latest_market_snapshot_v2(row["symbol"])
        from services.portfolio_values import position_values
        data.append({**row,**position_values(row,snap),"price_status":sync.get(row["symbol"])})
    return jsonify({"success": True, "data": data})


@features_bp.post("/api/portfolio")
def api_portfolio_upsert():
    body = request.get_json(silent=True) or {}
    try:
        symbol = _symbol(body.get("symbol"))
        quantity = float(body.get("quantity", 0))
        avg_cost = float(body.get("avg_cost", 0))
        if quantity < 0 or avg_cost < 0:
            raise ValueError("quantity và avg_cost phải >= 0")
        row = upsert_holding(symbol, quantity, avg_cost, str(body.get("note") or ""))
        return jsonify({"success": True, "data": row}), 201
    except (ValueError, TypeError) as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.delete("/api/portfolio/<symbol>")
def api_portfolio_delete(symbol: str):
    try:
        return jsonify({"success": remove_holding(_symbol(symbol))})
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.get("/api/monitor/<symbol>/history")
def api_monitor_history(symbol: str):
    try:
        return jsonify({"success": True, "data": get_monitor_history_v2(_symbol(symbol), int(request.args.get("limit", 20)))})
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.get("/api/monitor/<symbol>/5d")
def api_monitor_5d(symbol: str):
    try:
        from services.price_history_refresh import refresh_universe
        if os.getenv("EOD_ENABLED","false").lower() not in ("true","1"):refresh_universe([_symbol(symbol)])
        analysis = analyze_symbol(_symbol(symbol), sessions=5)
        if analysis.get("success") and analysis.get("final_score") is not None and analysis.get("scoring_trade_date")==analysis.get("end_date"):
            analysis = recommend(analysis)
        else:
            analysis["signal_status"]="analysis_required"
        return jsonify(analysis), 200 if analysis.get("success") else 409
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@features_bp.post("/api/monitor/run")
def api_monitor_run():
    result = run_once()
    return jsonify(result), 200 if result.get("success") else 207


@features_bp.get("/api/recommendations/latest")
def api_recommendations():
    return jsonify({"success": True, "data": list_recommendations(limit=int(request.args.get("limit", 50)))})


@features_bp.get("/api/analysis-data/<symbol>")
def api_analysis_data(symbol: str):
    """Unified on-demand Analysis page payload.

    Loads technical OHLCV once, computes scores for the requested symbol directly,
    and therefore does not require the symbol to exist in the latest screening file.
    """
    try:
        from services.symbol_validation_service import validate_analysis_symbol

        validation = validate_analysis_symbol(symbol)
        if not validation.get("valid"):
            reason = validation.get("reason")
            status_code = 400
            if reason == "SYMBOL_NOT_FOUND":
                status_code = 404
            elif reason == "REFERENCE_UNAVAILABLE":
                status_code = 503
            return jsonify({
                "success": False,
                "error": validation.get("message"),
                "reason": reason,
                "symbol": validation.get("symbol"),
                "upstream_status":validation.get("upstream_status"),
                "error_type":validation.get("error_type"),
                "source_notice":validation.get("source_notice"),
            }), status_code

        code = validation["symbol"]
        from services.analysis_service import get_analysis_bundle

        if request.args.get("scope") == "technical":
            from services.analysis_service import build_technical_bundle
            try:
                technical, chart = build_technical_bundle(code, chart_days=int(request.args.get("chart_days",90)))
                from screening.scoring_engine import score_stock
                technical_scoring = score_stock(code, technical, None)
                data = {"success":True,"symbol":code,"technical":technical,"chart":chart,"fundamental":None,"scoring":technical_scoring,"monitor":None,"errors":{},"scope":"technical"}
            except Exception as exc:
                data = {"success":False,"symbol":code,"technical":None,"chart":[],"error":str(exc) if getattr(exc,"code",None) else "Không tải được dữ liệu kỹ thuật.","reason":getattr(exc,"code","technical_unavailable"),"upstream_status":getattr(exc,"upstream_status",None),"source_notice":getattr(exc,"source_notice",None)}
        else:
            data = get_analysis_bundle(code, chart_days=int(request.args.get("chart_days", 90)))
            try:
                from services.analysis_snapshot_service import persist_analysis_bundle
                data["snapshot_persistence"] = persist_analysis_bundle(data)
            except Exception:
                # Persistence failure must not destroy a valid analysis response.
                data["snapshot_persistence"] = {"saved":False,"reason":"snapshot_storage_failed","message":"Phân tích đã xong nhưng chưa lưu được kết quả; có thể thử lại"}
        if isinstance(data, dict):
            data["symbol_meta"] = {
                "symbol": code,
                "exists": True,
                "is_bank": bool(validation.get("is_bank")),
                "sector_group": validation.get("sector_group"),
                "fundamental_mode": validation.get("fundamental_mode"),
            }
        return jsonify(data), 200 if data.get("success") else 502
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "error": f"{type(exc).__name__}: {exc}"}), 500


@features_bp.get("/api/raw-analysis/<symbol>")
def api_raw_analysis(symbol: str):
    """Raw technical/fundamental analysis without invoking Ollama."""
    try:
        code = _symbol(symbol)
        analysis_type = str(request.args.get("type", "technical")).lower().strip()
        if analysis_type == "technical":
            try:
                from analysis.technical import get_technical_summary  # type: ignore
            except Exception:
                from technical import get_technical_summary  # type: ignore
            data = get_technical_summary(code)
        elif analysis_type == "fundamental":
            try:
                from analysis.fundamental import get_fundamental_summary  # type: ignore
            except Exception:
                from fundamental import get_fundamental_summary  # type: ignore
            data = get_fundamental_summary(code)
        else:
            return jsonify({"success": False, "error": "type chỉ nhận technical hoặc fundamental"}), 400
        from flask import g
        failures=getattr(g,'financial_errors',[])
        has_statements = any(data.get(k) for k in ('ratios', 'income', 'cash_flow'))
        has_balance = any((data.get('balance') or {}).get(k) is not None for k in ('total_assets', 'total_debt', 'equity', 'cash', 'current_assets', 'current_liabilities'))
        if analysis_type == 'fundamental' and failures and not (has_statements or has_balance):
            return jsonify(success=False,symbol=code,type=analysis_type,data=data,reason='financial_source_unavailable',errors=failures),502
        return jsonify({"success": True, "symbol": code, "type": analysis_type, "data": data})
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc),"reason":getattr(exc,"code",None),"upstream_status":getattr(exc,"upstream_status",None),"source_notice":getattr(exc,"source_notice",None)}),502 if getattr(exc,"code",None) else 500


@features_bp.get("/api/chart/<symbol>")
def api_chart(symbol: str):
    try:
        code = _symbol(symbol)
        try:
            from analysis.technical import get_chart_data  # type: ignore
        except Exception:
            from technical import get_chart_data  # type: ignore
        return jsonify({"success": True, "symbol": code, "data": get_chart_data(code, days=int(request.args.get("days", 30)))})
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500


@features_bp.post('/api/chat/conversations')
def create_chat_conversation():
    from services.chat_conversations import create
    return jsonify(success=True,id=create()),201

@features_bp.get('/api/chat/conversations/<conversation_id>')
def read_chat_conversation(conversation_id):
    from services.chat_conversations import read
    value=read(conversation_id)
    return (jsonify(value),200) if value else (jsonify(success=False,error='Không tìm thấy hội thoại'),404)

@features_bp.post('/api/chat/conversations/<conversation_id>/turns')
def submit_chat_turn(conversation_id):
    from services.chat_conversations import submit
    value,status=submit(conversation_id,request.get_json(silent=True) or {})
    return jsonify(value),status

@features_bp.post('/api/chat/conversations/<conversation_id>/prompts')
def chat_prompts(conversation_id):
    from services.chat_conversations import read
    from services.chat_prompts import prompts
    conversation=read(conversation_id)
    if not conversation:return jsonify(success=False,error='Không tìm thấy hội thoại'),404
    body=request.get_json(silent=True) or {}
    if not isinstance(body,dict):return jsonify(success=False,error='Ngữ cảnh không hợp lệ'),400
    last=next((t.get('response') or {} for t in reversed(conversation['turns']) if t['status']=='complete'),{})
    from services.chat_audit import audit
    with audit() as usage:value=prompts(body,conversation['state'],last)
    return jsonify(success=True,**value,usage=dict(usage))

@features_bp.post('/api/chat/conversations/<conversation_id>/analyze')
def chat_request_analysis(conversation_id):
    from flask import current_app,g
    from services.chat_conversations import read
    from services import analysis_jobs as jobs
    if not read(conversation_id):return jsonify(success=False,error='Không tìm thấy hội thoại'),404
    from services.runtime_checks import stock_runtime_error
    problem=stock_runtime_error()
    if problem:return jsonify(problem),503
    body=request.get_json(silent=True) or {}
    try:
        code=jobs.symbol_code(body.get('symbol'))
        worker=jobs.start_worker(current_app._get_current_object());job_id,created=jobs.register(code,90,request_id=getattr(g,'request_id',None));worker.wake.set()
        with jobs.connection() as c:c.execute('INSERT OR IGNORE INTO chat_analysis_watches VALUES(?,?,?)',(conversation_id,job_id,code))
        return jsonify(success=True,job_id=job_id,symbol=code,created=created),202
    except (ValueError,TypeError):return jsonify(success=False,error='Mã không hợp lệ'),400

@features_bp.get('/chat/source/<source_id>')
def chat_source(source_id):
    from flask import render_template
    from services.analysis_jobs import connection,decode
    with connection() as c:
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='chat_source_records'").fetchone()
        row=c.execute('SELECT payload_json FROM chat_source_records WHERE id=?',(source_id,)).fetchone() if exists else None
    if not row:return 'Không tìm thấy bản dữ liệu nguồn',404
    return render_template('chat_source.html',page='chat_source',title='Dữ liệu đối chiếu Chat AI',source=decode(row['payload_json']),source_id=source_id)


@features_bp.post("/api/news/article-chat")
def api_article_chat():
    from agent.article_chat import ask_article
    result,status=ask_article(request.get_json(silent=True) or {})
    return jsonify(result),status


@features_bp.post("/api/chat")
def api_chat():
    body = request.get_json(silent=True) or {}
    if body.get("analysis_context_id") or body.get("page")=="analysis":
        from agent.analysis_chat import ask_analysis
        result,status=ask_analysis(body)
        return jsonify(result),status
    news_id = body.get("news_id")
    if news_id is not None and (not isinstance(news_id, int) or isinstance(news_id,bool) or news_id<1):
        return jsonify(success=False,error="news_id không hợp lệ"),400
    result = ask_chatbot(
        message=str(body.get("message") or ""),
        news_id=news_id,
        page=str(body.get("page") or ""),
        symbol=str(body.get("symbol") or ""),
    )
    return jsonify(result), 200 if result.get("success") else 503



@features_bp.post("/api/screener/run")
def api_screener_run():
    body = request.get_json(silent=True) or {}
    try:
        result = run_web_screener(
            body.get("symbols"),
            force_refresh=bool(body.get("force_refresh", False)),
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({
            "success": False,
            "error": f"{type(exc).__name__}: {exc}",
        }), 500


@features_bp.get("/api/screener/latest")
def api_screener_latest():
    result = latest_web_screener()
    if result is not None:
        return jsonify(result)

    # Backward-compatible fallback: before the first web run, still show the
    # latest terminal/batch result that the Screener page used historically.
    rows = latest_screening_rows()
    return jsonify({
        "success": True,
        "web_screener_version": "1.0",
        "source": "batch_results_fallback",
        "count": len(rows),
        "eligible_count": sum(1 for row in rows if row.get("eligible")),
        "errors": [],
        "generated_at": None,
        "data": rows,
    })


@features_bp.get("/api/dashboard/summary")
def api_dashboard_summary():
    from services.price_history_refresh import refresh_universe
    refresh_universe(["VNINDEX","VN30"])
    # Top Screening follows the most recent Web Screener result after the user
    # runs Screener from the UI. Before the first web run, preserve the existing
    # terminal/batch fallback.
    web_screening = latest_web_screener()
    web_rows = (
        web_screening.get("data")
        if isinstance(web_screening, dict)
        and isinstance(web_screening.get("data"), list)
        else None
    )

    if web_rows is not None:
        rows = web_rows
        screening_source = "web_screener"
        screening_generated_at = web_screening.get("generated_at")
    else:
        rows = latest_screening_rows()
        screening_source = "batch_results"
        screening_generated_at = None

    top = sorted(
        rows,
        key=lambda x: float(x.get("final_score") or x.get("screening_score") or 0),
        reverse=True,
    )[:5]

    watchlist = get_watchlist()
    recs = list_recommendations(limit=5)
    return jsonify({
        "success": True,
        "top_stocks": top,
        "screening_source": screening_source,
        "screening_generated_at": screening_generated_at,
        "watchlist_count": len(watchlist),
        "portfolio_count": len(get_holdings()),
        "recent_recommendations": recs,
        "benchmarks": {
            "VNINDEX": get_latest_market_snapshot_v2("VNINDEX"),
            "VN30": get_latest_market_snapshot_v2("VN30"),
        },
    })


@features_bp.post("/api/prices/refresh")
def api_prices_refresh():
    if os.getenv("EOD_ENABLED","false").lower() in ("true","1"):
        return api_exchange_eod_refresh()
    from services.price_history_refresh import refresh_universe
    body=request.get_json(silent=True) or {}
    codes=[_symbol(x) for x in body.get("symbols",[])] if isinstance(body.get("symbols"),list) else []
    if not codes:codes=[x["symbol"] for x in get_watchlist()]+[x["symbol"] for x in get_holdings()]+["VNINDEX","VN30"]
    result=refresh_universe(codes[:30],force=True)
    return jsonify(success=all(x.get("success") for x in result.values()),data=result),200


@features_bp.get("/api/monitor/<symbol>/analysis-history")
def api_analysis_history(symbol):
    return jsonify(success=True,data=get_analysis_revisions(_symbol(symbol),limit=request.args.get("limit",20)))


@features_bp.get('/api/eod/status')
def api_exchange_eod_status():
    from services.exchange_eod_scheduler import connect,settings,read_calendar,trading_day,VN
    from database import get_db_path
    selected_date=request.args.get('session_date')
    if selected_date:
        from datetime import date
        try:date.fromisoformat(selected_date)
        except ValueError:return jsonify(success=False,error='Ngày phiên không hợp lệ'),400
    with connect(get_db_path()) as c:
        rows=c.execute("SELECT * FROM exchange_eod_jobs WHERE session_date=? ORDER BY symbol",(selected_date,)).fetchall() if selected_date else c.execute("SELECT j.* FROM exchange_eod_jobs j WHERE j.session_date=(SELECT MAX(k.session_date) FROM exchange_eod_jobs k WHERE k.symbol=j.symbol) ORDER BY j.symbol").fetchall()
    tracked={x["symbol"] for x in get_watchlist()+get_holdings()}
    latest={}
    for row in rows:
        if row["symbol"] not in tracked:continue
        item=dict(row)
        if request.args.get('symbol')!=row['symbol']:item.pop('metrics_json',None)
        latest.setdefault(row['symbol'],item)
    from datetime import datetime
    market_day=trading_day(datetime.now(VN).date(),read_calendar())
    return jsonify(success=True,enabled=os.getenv('EOD_ENABLED','false').lower() in ('true','1'),schedule=settings(),calendar=read_calendar(),market_day=market_day,data=latest)

@features_bp.post('/api/eod/refresh')
def api_exchange_eod_refresh():
    from services.exchange_eod_scheduler import start_exchange_eod
    manager=start_exchange_eod()
    if manager is None:return jsonify(success=False,error='Chưa bật EOD_ENABLED'),409
    with manager.metadata_lock:
        manager.metadata_cache.clear();manager.listing_day=None
    body=request.get_json(silent=True) or {}
    try:codes=[_symbol(x) for x in body['symbols']] if isinstance(body.get('symbols'),list) and body['symbols'] else None
    except ValueError:return jsonify(success=False,error='Mã cổ phiếu không hợp lệ'),400
    manager.enqueue(manual=True,symbols=codes)
    return jsonify(success=True,queued=True),202
