"""Utility package for the Real-Time Stock Market Dashboard."""

from .data_loader import (
    PERIOD_MAP,
    POPULAR_TICKERS,
    fetch_company_info,
    fetch_history,
    fetch_history_by_dates,
    fetch_multiple_closes,
    to_csv_bytes,
)
from .indicators import add_all_indicators, ema, macd, rsi, sma

__all__ = [
    "PERIOD_MAP",
    "POPULAR_TICKERS",
    "fetch_company_info",
    "fetch_history",
    "fetch_history_by_dates",
    "fetch_multiple_closes",
    "to_csv_bytes",
    "add_all_indicators",
    "ema",
    "macd",
    "rsi",
    "sma",
]
