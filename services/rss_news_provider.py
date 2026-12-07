"""Verified public RSS metadata only. No article-body scraping or market APIs."""
import json
import os
import threading
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import feedparser
import requests
from database import news as db
from services.cafef_news_provider import plain
from services.news_urls import canonical_url

VN = ZoneInfo("Asia/Ho_Chi_Minh")
ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(VN).isoformat()


def source_config():
    path = Path(os.getenv("NEWS_SOURCES_CONFIG", str(ROOT / "config/news_sources.json")))
    if not path.is_absolute():
        path = ROOT / path
    sources = json.loads(path.read_text(encoding="utf8"))["sources"]
    selected = {x.strip() for x in os.getenv("NEWS_ENABLED_SOURCES", "").split(",") if x.strip()}
    for source in sources:
        source["enabled"] = bool(source.get("enabled")) and (not selected or source["id"] in selected)
    return sources


def normalize_entry(entry, source, feed_id, fetched_at):
    title = plain(entry.get("title"))
    url = str(entry.get("link") or "").strip()
    identity = canonical_url(url)
    if not title:
        raise ValueError("missing_title")
    value = entry.get("published")
    if not value:
        raise ValueError("missing_publication_date")
    try:
        published = parsedate_to_datetime(value)
    except (ValueError, TypeError):
        published = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if published.tzinfo is None:
        raise ValueError("publication_timezone_missing")
    if published > datetime.now(published.tzinfo):
        raise ValueError("future_publication_date")
    fulltext="\n".join(plain(x.get("value")) for x in entry.get("content",[]) if isinstance(x,dict))
    return {"content": fulltext, "external_id": identity, "title": title, "summary": plain(entry.get("summary") or entry.get("description"))[:600] or None,
            "source": source, "url": url, "original_url": url, "published_at": published.astimezone(VN).isoformat(),
            "fetched_at": fetched_at, "feed_id": feed_id, "related_symbols": []}


class MultiSourceRSSProvider:
    collect_when_empty = True

    def __init__(self):
        self._lock = threading.Lock()
        self._status = None

    def status(self):
        try:
            sources = source_config()
        except (OSError, ValueError, KeyError):
            return {"available": False, "provider": "multi_source_rss", "reason": "news_sources_config_invalid", "retryable": False, "sources": [], "feeds": []}
        feeds = [dict(db.feed_state(f["id"]), feed_id=f["id"], source=s["label"], url=f["url"])
                 for s in sources if s["enabled"] for f in s.get("feeds", []) if f.get("enabled") and f.get("verified")]
        observed = [f for f in feeds if "available" in f]
        ok = any(f.get("available") for f in observed) if observed else bool(feeds)
        return {"available": ok, "provider": "multi_source_rss", "retryable": True,
                "reason": None if observed and ok else "not_yet_fetched" if not observed else "rss_fetch_failed",
                "partial": bool(observed) and not all(f.get("available") for f in observed),
                "fetched": sum(f.get("fetched", 0) for f in observed), "normalized": sum(f.get("normalized", 0) for f in observed),
                "http_requests": sum(f.get("http_requests", 0) for f in observed), "sources": sources, "feeds": feeds}

    def fetch_latest(self, symbols):
        rows = []
        statuses = []
        urls = set()
        for source in source_config():
            if not source["enabled"]:
                continue
            for feed in source.get("feeds", []):
                if not feed.get("enabled") or not feed.get("verified") or feed["url"] in urls:
                    continue
                urls.add(feed["url"])
                part, state = self._fetch(source, feed)
                rows.extend(part)
                statuses.append(state)
        ok = any(x.get("available") for x in statuses)
        with self._lock:
            self._status = {"available": ok, "reason": None if ok else "rss_fetch_failed", "partial": bool(statuses) and not all(x.get("available") for x in statuses),
                            "fetched": sum(x.get("fetched", 0) for x in statuses), "normalized": len(rows),
                            "rss_rejected": sum(x.get("rss_rejected", 0) for x in statuses),
                            "http_requests": sum(x.get("http_requests", 0) for x in statuses)}
        return rows

    def _fetch(self, source, feed):
        started = time.perf_counter()
        old = db.feed_state(feed["id"])
        if old.get("url") != feed["url"] or old.get("source") != source["label"]:
            old = {}
        state = dict(old, available=False, feed_id=feed["id"], source=source["label"], url=feed["url"], last_attempt_at=now(),
                     fetched=0, normalized=0, rss_rejected=0, http_requests=0, retry_count=0, not_modified=False)
        headers = {"User-Agent": "AIStock/1.0 (local research RSS reader)", "Accept": "application/rss+xml, application/xml, text/xml"}
        if old.get("etag"):
            headers["If-None-Match"] = old["etag"]
        if old.get("last_modified"):
            headers["If-Modified-Since"] = old["last_modified"]
        max_retries = max(0, min(int(os.getenv("NEWS_RSS_RETRIES", "1")), 2))
        limit = max(1, min(int(os.getenv("NEWS_FETCH_LIMIT", "100")), 500))
        rows = []
        if float(old.get("retry_not_before", 0)) > time.time():
            state["reason"] = "source_backoff"
        else:
            for attempt in range(max_retries + 1):
                try:
                    state["http_requests"] += 1
                    state["retry_count"] = attempt
                    response = requests.get(feed["url"], headers=headers, timeout=(5, 15))
                    state["http_status"] = response.status_code
                    if response.status_code == 304:
                        if not old.get("last_success_at"):
                            raise ValueError("not_modified_without_cache")
                        state.update(available=True, reason=None, not_modified=True, last_success_at=now())
                        break
                    if response.status_code in {429, 500, 502, 503, 504}:
                        retry_after = response.headers.get("Retry-After", "")
                        wait = min(5, 0.5 * 2 ** attempt)
                        if retry_after:
                            try:
                                wait = int(retry_after) if retry_after.isdigit() else max(0, (parsedate_to_datetime(retry_after) - datetime.now(VN)).total_seconds())
                                state["retry_not_before"] = time.time() + wait
                            except (ValueError, TypeError):
                                pass
                        if attempt < max_retries and wait <= 30:
                            time.sleep(wait)
                            continue
                    response.raise_for_status()
                    if len(response.content) > 4 * 1024 * 1024:
                        raise ValueError("rss_too_large")
                    parsed = feedparser.parse(response.content)
                    if not parsed.get("version") or (parsed.get("bozo") and not parsed.entries):
                        raise ValueError("invalid_rss")
                    fetched_at = now()
                    state["fetched"] = min(len(parsed.entries), limit)
                    for entry in parsed.entries[:limit]:
                        try:
                            rows.append(normalize_entry(entry, source["label"], feed["id"], fetched_at))
                        except (ValueError, TypeError, OverflowError):
                            state["rss_rejected"] += 1
                    state.update(available=True, reason=None, normalized=len(rows), last_success_at=now(),
                                 etag=response.headers.get("ETag"), last_modified=response.headers.get("Last-Modified"), retry_not_before=0)
                    break
                except (requests.Timeout, requests.ConnectionError) as exc:
                    state["reason"] = type(exc).__name__
                    if attempt < max_retries:
                        time.sleep(min(5, 0.5 * 2 ** attempt))
                        continue
                    break
                except (requests.RequestException, ValueError, TypeError) as exc:
                    state["reason"] = "http_" + str(state.get("http_status")) if isinstance(exc, requests.RequestException) else str(exc)
                    break
        state["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        db.save_feed_state(feed["id"], state)
        return rows, state
