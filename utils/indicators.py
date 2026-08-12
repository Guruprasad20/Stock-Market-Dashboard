"""Technical indicator calculations (pure pandas/numpy, no I/O)."""

from __future__ import annotations

import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window=window, min_periods=window).mean()


def ema(series: pd.Series, window: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=window, adjust=False, min_periods=window).mean()


def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Relative Strength Index using Wilder's smoothing."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    avg_gain = gain.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()

    rs = avg_gain / avg_loss.replace(0.0, pd.NA)
    out = 100 - (100 / (1 + rs))
    # When there are no losses at all RSI is 100; no gains -> 0.
    out = out.where(avg_loss != 0, 100.0)
    out = out.where(avg_gain != 0, out.where(avg_loss == 0, 0.0))
    return out.astype("float64")


def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """MACD line, signal line and histogram."""
    macd_line = ema(series, fast) - ema(series, slow)
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame(
        {
            "MACD": macd_line,
            "MACD_SIGNAL": signal_line,
            "MACD_HIST": macd_line - signal_line,
        }
    )


def add_all_indicators(
    df: pd.DataFrame,
    sma_windows: tuple[int, ...] = (20, 50),
    ema_window: int = 20,
    rsi_window: int = 14,
) -> pd.DataFrame:
    """Return a copy of ``df`` enriched with SMA/EMA/RSI/MACD columns.

    ``df`` must contain a ``Close`` column.
    """
    if df is None or df.empty or "Close" not in df.columns:
        return pd.DataFrame()

    out = df.copy()
    close = out["Close"].astype("float64")

    for window in sma_windows:
        out[f"SMA_{window}"] = sma(close, window)
    out[f"EMA_{ema_window}"] = ema(close, ema_window)
    out["RSI"] = rsi(close, rsi_window)
    out = out.join(macd(close))

    out["Daily_Return_%"] = close.pct_change() * 100
    return out
