"""Data access layer: yfinance / Finnhub fetching, caching and cleaning."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd
import requests
import streamlit as st
import yfinance as yf

CACHE_TTL = 300  # seconds - keeps us well inside free-tier rate limits.

# label -> (yfinance period, yfinance interval)
PERIOD_MAP: dict[str, tuple[str, str]] = {
    "1D": ("1d", "5m"),
    "5D": ("5d", "15m"),
    "1M": ("1mo", "1h"),
    "6M": ("6mo", "1d"),
    "1Y": ("1y", "1d"),
    "5Y": ("5y", "1wk"),
    "MAX": ("max", "1mo"),
}

POPULAR_TICKERS: list[str] = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "TSLA",
    "NVDA",
    "META",
    "JPM",
    "SPY",
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "HDFCBANK.NS",
    "^NSEI",
]


class DataError(Exception):
    """Raised when market data cannot be retrieved or is unusable."""


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(col[0]) for col in df.columns]
    return df


def _clean_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise a yfinance history frame into a tidy OHLCV frame."""
    if df is None or df.empty:
        return pd.DataFrame()

    out = _flatten_columns(df.copy())
    out = out.rename(columns={c: str(c).title().replace(" ", "_") for c in out.columns})

    keep = [c for c in ["Open", "High", "Low", "Close", "Adj_Close", "Volume"] if c in out.columns]
    if "Close" not in keep:
        return pd.DataFrame()
    out = out[keep]

    out.index = pd.to_datetime(out.index)
    try:
        if out.index.tz is not None:
            out.index = out.index.tz_localize(None)
    except (AttributeError, TypeError):
        pass

    out.index.name = "Date"
    out = out[~out.index.duplicated(keep="last")].sort_index()
    out = out.apply(pd.to_numeric, errors="coerce")
    out = out.dropna(subset=["Close"])
    if "Volume" in out.columns:
        out["Volume"] = out["Volume"].fillna(0)
    return out


def normalize_ticker(ticker: str) -> str:
    return (ticker or "").strip().upper()


def fetch_via_requests_api(ticker: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    """Fallback fetcher using raw HTTP Requests API directly."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    params = {"range": period, "interval": interval}

    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        result = data["chart"]["result"][0]
        timestamps = result["timestamp"]
        indicators = result["indicators"]["quote"][0]

        df = pd.DataFrame(
            {
                "Open": indicators.get("open"),
                "High": indicators.get("high"),
                "Low": indicators.get("low"),
                "Close": indicators.get("close"),
                "Volume": indicators.get("volume"),
            },
            index=pd.to_datetime(timestamps, unit="s"),
        )
        return _clean_ohlcv(df)
    except Exception as exc:
        raise DataError(f"Failed to retrieve data via Requests API: {exc}") from exc


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_history(ticker: str, period_label: str = "1Y") -> pd.DataFrame:
    """Fetch OHLCV history for a preset timeframe label (see ``PERIOD_MAP``)."""
    symbol = normalize_ticker(ticker)
    if not symbol:
        raise DataError("Please enter a ticker symbol.")

    period, interval = PERIOD_MAP.get(period_label, PERIOD_MAP["1Y"])
    try:
        raw = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=False)
        if raw.empty:
            raw = fetch_via_requests_api(symbol, period, interval)
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        try:
            raw = fetch_via_requests_api(symbol, period, interval)
        except Exception:
            raise DataError(f"Network/API error while loading '{symbol}': {exc}") from exc
    except Exception as exc:
        raise DataError(f"Could not load data for '{symbol}': {exc}") from exc

    data = _clean_ohlcv(raw)
    if data.empty:
        raise DataError(
            f"No data returned for '{symbol}'. Check the symbol "
            "(Indian stocks need a .NS/.BO suffix) or try another timeframe."
        )
    return data


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_history_by_dates(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Fetch daily OHLCV history for an explicit date range (inclusive end)."""
    symbol = normalize_ticker(ticker)
    if not symbol:
        raise DataError("Please enter a ticker symbol.")
    if start >= end:
        raise DataError("Start date must be before end date.")

    try:
        raw = yf.Ticker(symbol).history(
            start=start.isoformat(),
            end=(end + dt.timedelta(days=1)).isoformat(),
            interval="1d",
            auto_adjust=False,
        )
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise DataError(f"Network/API error while loading '{symbol}': {exc}") from exc
    except Exception as exc:
        raise DataError(f"Could not load data for '{symbol}': {exc}") from exc

    data = _clean_ohlcv(raw)
    if data.empty:
        raise DataError(f"No rows for '{symbol}' between {start} and {end}.")
    return data


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_company_info(ticker: str) -> dict[str, Any]:
    """Company metadata and fundamentals. Returns ``{}`` when unavailable."""
    symbol = normalize_ticker(ticker)
    if not symbol:
        return {}
    try:
        info = yf.Ticker(symbol).get_info()
    except Exception:
        return {}

    if not isinstance(info, dict):
        return {}

    fields = (
        "longName",
        "shortName",
        "symbol",
        "sector",
        "industry",
        "country",
        "website",
        "currency",
        "exchange",
        "longBusinessSummary",
        "marketCap",
        "trailingPE",
        "forwardPE",
        "dividendYield",
        "beta",
        "fiftyTwoWeekHigh",
        "fiftyTwoWeekLow",
        "dayHigh",
        "dayLow",
        "volume",
        "averageVolume",
        "previousClose",
        "regularMarketPrice",
    )
    return {key: info.get(key) for key in fields if info.get(key) is not None}


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_multiple_closes(tickers: tuple[str, ...], period_label: str = "1Y") -> pd.DataFrame:
    """Close-price frame (one column per ticker) for the comparison tool."""
    symbols = [normalize_ticker(t) for t in tickers if normalize_ticker(t)]
    symbols = list(dict.fromkeys(symbols))
    if not symbols:
        raise DataError("Select at least one ticker to compare.")

    frames: dict[str, pd.Series] = {}
    failed: list[str] = []
    for symbol in symbols:
        try:
            frames[symbol] = fetch_history(symbol, period_label)["Close"]
        except DataError:
            failed.append(symbol)

    if not frames:
        raise DataError(f"None of the selected tickers returned data: {', '.join(symbols)}")

    out = pd.DataFrame(frames).sort_index().ffill().dropna(how="all")
    out.attrs["failed"] = failed
    return out


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def fetch_finnhub_quote(ticker: str, api_key: str) -> dict[str, Any]:
    """Optional near-real-time quote via the Finnhub REST API (``requests``)."""
    symbol = normalize_ticker(ticker)
    if not symbol or not api_key:
        return {}
    try:
        response = requests.get(
            "https://finnhub.io/api/v1/quote",
            params={"symbol": symbol, "token": api_key},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return {}

    if not isinstance(payload, dict) or not payload.get("c"):
        return {}
    return {
        "price": payload.get("c"),
        "change": payload.get("d"),
        "change_pct": payload.get("dp"),
        "high": payload.get("h"),
        "low": payload.get("l"),
        "open": payload.get("o"),
        "prev_close": payload.get("pc"),
    }


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialise a dataframe (index included) to UTF-8 CSV bytes."""
    if df is None or df.empty:
        return b""
    return df.to_csv(index=True).encode("utf-8")
