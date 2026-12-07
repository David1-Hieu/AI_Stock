"""One APScheduler leader per SQLite database, across Flask workers/reloader."""
import atexit
import logging
import os
import signal
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from database import get_db_path
from database import news as db

logger = logging.getLogger(__name__)
VN = ZoneInfo("Asia/Ho_Chi_Minh")
_MANAGERS = {}
_GUARD = threading.Lock()


class ProcessFileLock:
    def __init__(self, path):
        self.path = Path(path)
        self.handle = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = self.path.open("a+b")
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError):
            handle.close()
            return False
        self.handle = handle
        return True

    def release(self):
        if self.handle is None:
            return
        try:
            self.handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


class NewsScheduler:
    def __init__(self, seconds=None):
        self.interval = float(seconds or max(1, int(os.getenv("NEWS_REFRESH_MINUTES", "15"))) * 60)
        self.lock = ProcessFileLock(str(get_db_path()) + ".news-scheduler.lock")
        self.stop_event = threading.Event()
        self.scheduler = None
        self.thread = None

    def collect(self):
        from services.portfolio_news_service import PortfolioNewsService
        result = PortfolioNewsService().refresh(trigger="scheduler")
        logger.info("news_scheduled_run pid=%s run=%s available=%s fetched=%s analyzed=%s seconds=%s", os.getpid(), result.get("run_id"), result.get("available"), result.get("fetched"), result.get("analyzed"), result.get("elapsed_seconds"))
        self.publish()
        return result

    def publish(self):
        job = self.scheduler.get_job("portfolio_news_refresh") if self.scheduler else None
        db.scheduler_state({"enabled": True, "leader_pid": os.getpid(), "interval_seconds": self.interval,
                            "heartbeat_at": datetime.now(VN).isoformat(), "next_run_at": job.next_run_time.isoformat() if job and job.next_run_time else None})

    def start(self):
        if self.thread and self.thread.is_alive():
            return self
        self.thread = threading.Thread(target=self._run, name="rss-scheduler-leader", daemon=True)
        self.thread.start()
        return self

    def _run(self):
        while not self.stop_event.is_set():
            if self.lock.acquire():
                try:
                    from apscheduler.schedulers.background import BackgroundScheduler
                    self.scheduler = BackgroundScheduler(timezone=VN, job_defaults={"max_instances": 1, "coalesce": True})
                    startup = os.getenv("NEWS_COLLECT_ON_STARTUP", "true").lower() in {"true", "1"}
                    options = {"next_run_time": datetime.now(VN)} if startup else {}
                    self.scheduler.add_job(self.collect, "interval", seconds=self.interval, id="portfolio_news_refresh", max_instances=1, coalesce=True, misfire_grace_time=60, **options)
                    self.scheduler.start()
                    self.publish()
                    logger.info("RSS scheduler leader pid=%s interval=%ss", os.getpid(), self.interval)
                    while not self.stop_event.wait(5):
                        self.publish()
                except Exception:
                    logger.exception("RSS scheduler failed; stock routes remain independent")
                finally:
                    if self.scheduler:
                        self.scheduler.shutdown(wait=True)
                        self.scheduler = None
                    try:
                        state = db.scheduler_state()
                        if state.get("leader_pid") == os.getpid():
                            db.scheduler_state(dict(state, enabled=False, next_run_at=None))
                    except Exception:
                        pass
                    self.lock.release()
                return
            self.stop_event.wait(5)

    def stop(self):
        if self.scheduler and self.scheduler.running:self.scheduler.pause()
        self.stop_event.set()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=35)


def start_news_scheduler():
    if os.getenv("NEWS_SCHEDULER_ENABLED", "true").lower() not in {"true", "1"} or os.getenv("NEWS_PROVIDER", "multi_source_rss") == "none":
        return None
    # The debug parent must not collect; the serving child owns the leader election.
    if os.getenv("FLASK_DEBUG", "0").lower() in {"true", "1"} and os.getenv("WERKZEUG_RUN_MAIN") != "true":
        return None
    key = str(get_db_path())
    with _GUARD:
        if key not in _MANAGERS:
            _MANAGERS[key] = NewsScheduler().start()
        if threading.current_thread() is threading.main_thread() and not getattr(start_news_scheduler, "_signal_registered", False):
            previous = signal.getsignal(signal.SIGTERM)
            def terminate(signum, frame):
                stop_news_schedulers()
                if callable(previous):previous(signum, frame)
                else:raise SystemExit(0)
            signal.signal(signal.SIGTERM, terminate)
            start_news_scheduler._signal_registered = True
        return _MANAGERS[key]


def stop_news_schedulers():
    for manager in list(_MANAGERS.values()):
        manager.stop()
    _MANAGERS.clear()


atexit.register(stop_news_schedulers)
