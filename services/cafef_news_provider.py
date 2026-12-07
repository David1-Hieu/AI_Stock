"""CafeF RSS transport and normalization; never fetch article bodies."""
import os
import threading
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit
from services.news_urls import canonical_url
import requests
import feedparser

class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
    def handle_data(self,data): self.parts.append(data)

def plain(value):
    parser=_Text();parser.feed(str(value or ""))
    return " ".join(" ".join(parser.parts).split())

class CafeFRSSNewsProvider:
    def __init__(self):
        self.url=os.getenv("CAFEF_RSS_URL","https://cafef.vn/thi-truong-chung-khoan.rss")
        self.limit=max(1,min(int(os.getenv("NEWS_FETCH_LIMIT","50")),200))
        self._status={"available":True,"provider":"cafef_rss","reason":None}
        self._lock=threading.Lock()
    def status(self):
        with self._lock:return dict(self._status)
    def fetch_latest(self,symbols):
        urls=list(dict.fromkeys(x.strip() for x in os.getenv("CAFEF_RSS_URLS",self.url).split(',') if x.strip()))
        rows=[];statuses=[];seen=set()
        for url in urls:
            part=self._fetch_feed(url);statuses.append(dict(self.status(),url=url))
            for row in part:
                if row['external_id'] not in seen:rows.append(row);seen.add(row['external_id'])
        ok=any(s.get('available') for s in statuses)
        with self._lock:self._status={"provider":"cafef_rss","available":ok,"retryable":True,"reason":None if ok else "rss_fetch_failed","partial":any(not s.get('available') for s in statuses),"feeds":statuses,"fetched":sum(s.get('fetched',0) for s in statuses),"rss_rejected":sum(s.get('rss_rejected',0) for s in statuses),"rss_duplicates":sum(s.get('rss_duplicates',0) for s in statuses),"normalized":len(rows)}
        return rows

    def _fetch_feed(self,url):
        try:
            response=requests.get(url,timeout=(5,15),headers={"User-Agent":"AIStock/1.0 (portfolio RSS reader)","Accept":"application/rss+xml, application/xml, text/xml"})
            response.raise_for_status()
            feed=feedparser.parse(response.content)
            if not feed.get("version") or (feed.get("bozo") and not feed.entries):
                raise ValueError("Invalid RSS")
            rows=[];seen=set();rejected=0;duplicates=0
            fetched=datetime.now(timezone.utc).isoformat()
            for entry in feed.entries[:self.limit]:
                try:
                    url=str(entry.get("link") or "").strip()
                    parts=urlsplit(url)
                    if parts.scheme not in {"http","https"} or not parts.hostname:raise ValueError("Invalid link")
                    title=plain(entry.get("title"))
                    if not title:raise ValueError("Missing title")
                    published=parsedate_to_datetime(entry.get("published") or "")
                    if published.tzinfo is None:raise ValueError("Missing timezone")
                    identity=canonical_url(url)
                    if identity in seen:duplicates+=1;continue
                    seen.add(identity)
                    rows.append({"external_id":identity,"title":title,"summary":plain(entry.get("summary") or entry.get("description")) or None,"source":"CafeF","url":url,"published_at":published.astimezone(timezone.utc).isoformat(),"fetched_at":fetched})
                except (ValueError,TypeError,OverflowError):rejected+=1
            with self._lock:self._status={"available":True,"provider":"cafef_rss","reason":None,"fetched":min(len(feed.entries),self.limit),"normalized":len(rows),"rss_rejected":rejected,"rss_duplicates":duplicates}
            return rows
        except (requests.RequestException,ValueError,TypeError):
            with self._lock:self._status={"available":False,"provider":"cafef_rss","reason":"rss_fetch_failed","retryable":True}
            return []
