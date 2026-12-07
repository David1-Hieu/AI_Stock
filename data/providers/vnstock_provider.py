"""Vnstock 6 adapter. All broker credentials stay inside vnstock-oapi."""
from datetime import date
import os
import numpy as np
import pandas as pd
from .base import MarketDataProvider

INDEX_SYMBOLS = {"VNINDEX", "VN30", "VN100", "HNXINDEX", "HNX30", "UPCOMINDEX"}

def _standardize(raw_df, source):
    if not isinstance(raw_df, pd.DataFrame) or raw_df.empty:
        raise ValueError("Nguồn dữ liệu không có nến giá trong khoảng yêu cầu.")
    frame = raw_df.rename(columns={"time": "date"}).copy()
    cols = ["date", "open", "high", "low", "close", "volume"]
    if not all(c in frame for c in cols):
        raise ValueError("Nguồn dữ liệu thiếu cột OHLCV bắt buộc.")
    final_columns=[c for c in ("is_final","is_closed") if c in frame]
    frame = frame[cols+final_columns]
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].dt.tz is not None:
        frame["date"] = frame["date"].dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
    for col in cols[1:]: frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=cols)
    frame = frame[(frame["low"] > 0) & (frame["volume"] >= 0) & (frame["low"] <= frame[["open","close"]].min(axis=1)) & (frame["high"] >= frame[["open","close"]].max(axis=1))]
    frame = frame.sort_values("date", kind="stable").drop_duplicates("date", keep="last").reset_index(drop=True)
    if frame.empty: raise ValueError("Không có nến OHLCV hợp lệ.")
    if raw_df.attrs.get("closed_dates") is not None:frame.attrs["closed_dates"]=raw_df.attrs["closed_dates"]
    frame.attrs.update(provider=source, price_unit="thousand_vnd")
    return frame

class VnstockMarketDataProvider(MarketDataProvider):
    name = "vnstock6"
    def __init__(self, source=None):
        self.source = source or os.getenv("MARKET_DATA_SOURCE", "dnse").strip().lower()
    def get_ohlcv(self, symbol: str, start: date, end: date, interval="1D"):
        from vnstock import Market
        market = Market(self.source)
        instrument = market.index(symbol) if symbol in INDEX_SYMBOLS else market.equity(symbol)
        raw = instrument.ohlcv(start=str(start), end=str(end), interval=interval, compat="v5")
        frame = _standardize(raw, "vnstock6:" + self.source)
        if symbol in INDEX_SYMBOLS: frame.attrs["price_unit"] = "point"
        return frame
