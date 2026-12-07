"""Local EOD scheduler: Monday-Friday at 15:30 Asia/Ho_Chi_Minh.

The data layer upserts by actual ``trade_date`` returned by vnstock, therefore
weekends/holidays do not create duplicate trading sessions even if the scheduler
process runs.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from dotenv import load_dotenv

from monitoring.run_eod import run_once


def refresh_portfolio_news():
    from services.portfolio_news_service import PortfolioNewsService
    try:
        result = PortfolioNewsService().refresh()
        logging.getLogger(__name__).info("Portfolio news refresh: %s", result)
        return result
    except Exception as exc:
        logging.getLogger(__name__).warning("Portfolio news refresh failed: %s", type(exc).__name__)
        return {"available": False, "reason": "news_refresh_failed"}


def add_news_job(scheduler):
    if os.getenv("NEWS_PROVIDER", "cafef_rss") == "none":
        return
    scheduler.add_job(
        refresh_portfolio_news, "interval",
        minutes=max(1, int(os.getenv("NEWS_REFRESH_MINUTES", "15"))),
        id="portfolio_news_refresh", max_instances=1, coalesce=True,
        replace_existing=True,
    )


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    from database import init_db
    init_db()
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError as exc:
        raise SystemExit("Thiếu APScheduler. Chạy: pip install APScheduler>=3.10,<4") from exc

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    scheduler = BlockingScheduler(timezone="Asia/Ho_Chi_Minh")
    scheduler.add_job(
        run_once,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=30, timezone="Asia/Ho_Chi_Minh"),
        id="stock_analyze_eod",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    print("EOD scheduler đang chạy: Thứ 2-Thứ 6 lúc 15:30 (Asia/Ho_Chi_Minh). Ctrl+C để dừng.")
    from services.news_scheduler import start_news_scheduler
    start_news_scheduler()
    scheduler.start()


if __name__ == "__main__":
    main()
