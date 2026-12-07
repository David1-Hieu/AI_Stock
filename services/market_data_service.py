from services.source_diagnostics import upstream_status, source_service_notice, service_notice_message
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo
import logging
import re
import os
from dotenv import load_dotenv
from pathlib import Path
from data.providers.vnstock_provider import VnstockMarketDataProvider
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
logger = logging.getLogger(__name__)
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
INDEX_SYMBOLS = {"VNINDEX", "VN30", "VN100", "HNXINDEX", "HNX30", "UPCOMINDEX"}
DAILY_INTERVALS = {"1D", "D", "DAY", "DAILY"}

class MarketDataError(ValueError):
    def __init__(self, code, message, upstream_status=None, source_notice=None):
        self.code = code
        self.upstream_status=upstream_status
        self.source_notice=source_notice
        super().__init__(message)

class MarketDataService:
    def __init__(self):
        self.source = os.getenv("MARKET_DATA_SOURCE", "dnse").strip().lower()
        self.provider = VnstockMarketDataProvider(self.source)
    def get_price_history(self, symbol, start, end, interval="1D"):
        symbol = str(symbol).strip().upper()
        if not re.fullmatch(r"[A-Z0-9._-]{1,12}", symbol): raise ValueError("Mã không hợp lệ.")
        if str(start) > str(end): raise ValueError("Ngày bắt đầu phải trước ngày kết thúc.")
        interval = "1D" if interval.upper() in DAILY_INTERVALS else interval
        try:
            frame = self.provider.get_ohlcv(symbol, start, end, interval)
            if interval == "1D":
                frame["date"] = frame["date"].dt.normalize()
                frame = frame.drop_duplicates("date", keep="last").reset_index(drop=True)
            return frame
        except Exception as exc:
            # Provider exception strings may contain signed URLs; log only their type.
            logger.warning("Market data failed source=%s symbol=%s type=%s upstream_status=%s", self.source, symbol, type(exc).__name__,upstream_status(exc))
            code = str(getattr(exc, "code", ""))
            kind = type(exc).__name__
            if kind == "CredentialError" or "CREDENTIAL_MISSING" in code:
                raise MarketDataError("market_credentials_missing", f"Thiếu khóa truy cập nguồn {self.source.upper()}. Cấu hình {self.source.upper()}_API_KEY trong môi trường backend rồi khởi động lại.", upstream_status=upstream_status(exc)) from None
            if kind == "AuthError" or "AUTH" in code or "PERMISSION" in code:
                raise MarketDataError("market_auth_failed", f"Nguồn {self.source.upper()} từ chối xác thực hoặc quyền truy cập. Kiểm tra khóa và quyền tài khoản.", upstream_status=upstream_status(exc)) from None
            if kind == "RateLimitError":
                raise MarketDataError("market_rate_limited", "Nguồn giá giới hạn lượt gọi. Vui lòng thử lại sau.", upstream_status=upstream_status(exc)) from None
            notice = source_service_notice(exc)
            if notice:
                raise MarketDataError("market_source_maintenance", service_notice_message(notice, self.source), upstream_status=upstream_status(exc), source_notice=notice) from None
            if isinstance(exc, ValueError):
                raise MarketDataError("market_data_empty_or_invalid", "Nguồn không trả nến hợp lệ trong khoảng ngày yêu cầu.", upstream_status=upstream_status(exc)) from None
            raise MarketDataError("market_source_unavailable", f"Không kết nối được nguồn giá {self.source.upper()}. Vui lòng thử lại sau.", upstream_status=upstream_status(exc)) from None
    def get_ohlcv(self, symbol, days=180, interval="1D"):
        count = max(int(days), 1)
        end = datetime.now(VN_TZ).date()
        frame = self.get_price_history(symbol, end-timedelta(days=max(count*3,count+60)), end, interval)
        return frame.tail(count).reset_index(drop=True)
    def get_latest_price(self, symbol):
        frame = self.get_ohlcv(symbol, days=1)
        return {"symbol":symbol.upper(), "close":float(frame.iloc[-1]["close"]), "date":str(frame.iloc[-1]["date"].date()), "price_unit":frame.attrs.get("price_unit")}

@lru_cache(maxsize=1)
def get_market_data_service(): return MarketDataService()
