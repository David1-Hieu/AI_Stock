"""Compatibility import for existing callers; DNSE now runs through Vnstock 6."""
from .vnstock_provider import VnstockMarketDataProvider
class DNSEMarketDataProvider(VnstockMarketDataProvider):
    name = "dnse"
    def __init__(self): super().__init__(source="dnse")
