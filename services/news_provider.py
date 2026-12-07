"""News capability boundary. Vnstock 6.0.1 company.news has no implemented route."""
import os
from functools import lru_cache
from typing import Protocol
class NewsProvider(Protocol):
    def status(self) -> dict: ...
    def fetch_latest(self, symbols: list[str]) -> list[dict]: ...

class UnavailableNewsProvider:
    def status(self): return {"available":False,"reason":"news_provider_not_configured"}
    def fetch_latest(self,symbols): return []

@lru_cache(maxsize=4)
def _provider(name):
    if name == "multi_source_rss":
        from services.rss_news_provider import MultiSourceRSSProvider
        return MultiSourceRSSProvider()
    if name == "cafef_rss":
        from services.cafef_news_provider import CafeFRSSNewsProvider
        return CafeFRSSNewsProvider()
    return UnavailableNewsProvider()

def get_news_provider(): return _provider(os.getenv("NEWS_PROVIDER","multi_source_rss"))
