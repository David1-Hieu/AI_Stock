"""Durable analysis APIs; progress reads never call the market/finance gateway."""
from flask import Blueprint,current_app,g,jsonify,request
from services import analysis_jobs as jobs

analysis_jobs_bp=Blueprint("analysis_jobs",__name__)

def manager():return jobs.start_worker(current_app._get_current_object())

@analysis_jobs_bp.post("/api/analysis-jobs")
def register_analysis():
    from services.runtime_checks import stock_runtime_error
    error=stock_runtime_error()
    if error:return jsonify(error),503
    body=request.get_json(silent=True)
    if not isinstance(body,dict):return jsonify(success=False,error="Nội dung yêu cầu phải là JSON"),400
    try:
        if not isinstance(body.get("refresh",False),bool):raise ValueError()
        worker=manager()
        job_id,created=jobs.register(body.get("symbol"),body.get("chart_days",90),refresh=body.get("refresh",False),request_id=g.request_id)
        worker.wake.set();view=jobs.read_job(job_id)
        return jsonify(**view,created=created),202 if created or view["job"]["state"] in jobs.ACTIVE else 200
    except (ValueError,TypeError):return jsonify(success=False,error="Mã hoặc tham số phân tích không hợp lệ"),400

@analysis_jobs_bp.get("/api/analysis-state/<symbol>")
def analysis_state(symbol):
    try:
        jobs.recover_if_stopped()
        return jsonify(jobs.read_symbol(symbol,request.args.get("chart_days",90)))
    except (ValueError,TypeError):return jsonify(success=False,error="Tham số không hợp lệ"),400

@analysis_jobs_bp.get("/api/analysis-jobs/recent")
def recent_analysis():
    try:return jsonify(success=True,data=jobs.recent(request.args.get("limit",6)))
    except (ValueError,TypeError):return jsonify(success=False,error="Giới hạn không hợp lệ"),400

@analysis_jobs_bp.get("/api/analysis-jobs/<job_id>")
def job_status(job_id):
    try:
        jobs.recover_if_stopped();view=jobs.read_job(job_id,revision=request.args.get("revision"))
        return (jsonify(view),200) if view else (jsonify(success=False,error="Không tìm thấy tác vụ"),404)
    except (ValueError,TypeError):return jsonify(success=False,error="Phiên bản không hợp lệ"),400
