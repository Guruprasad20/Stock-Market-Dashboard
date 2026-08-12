"""Real-Time Stock Market Dashboard - Streamlit entry point.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from utils.data_loader import (
    PERIOD_MAP,
    POPULAR_TICKERS,
    DataError,
    fetch_company_info,
    fetch_history,
    fetch_history_by_dates,
    fetch_multiple_closes,
    normalize_ticker,
    to_csv_bytes,
)
from utils.indicators import add_all_indicators

APP_TITLE = "Real-Time Stock Market Dashboard"
ASSETS_DIR = Path(__file__).parent / "assets"

CHART_THEMES = {
    "Dark (Plotly)": "plotly_dark",
    "Midnight": "plotly_dark",
    "Light": "plotly_white",
    "Seaborn": "seaborn",
    "Ggplot2": "ggplot2",
}

UP_COLOR = "#00c853"
DOWN_COLOR = "#ff5252"


# --------------------------------------------------------------------------- #
# Page setup
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_css() -> None:
    css_file = ASSETS_DIR / "style.css"
    if css_file.exists():
        st.markdown(f"<style>{css_file.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def human_number(value: float | int | None, currency: str = "") -> str:
    """Format large numbers as 1.23T / 45.6B / 789.0M etc."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "N/A"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "N/A"

    sign = "-" if number < 0 else ""
    number = abs(number)
    for divisor, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if number >= divisor:
            return f"{sign}{currency}{number / divisor:,.2f}{suffix}"
    return f"{sign}{currency}{number:,.2f}"


def price_text(value: float | None, currency: str = "") -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{currency}{float(value):,.2f}"


def pct_text(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):+.2f}%"


# --------------------------------------------------------------------------- #
# Sidebar controls
# --------------------------------------------------------------------------- #
def sidebar_controls() -> dict:
    st.sidebar.markdown("## ⚙️ Controls")

    preset = st.sidebar.selectbox("Popular tickers", POPULAR_TICKERS, index=0)
    typed = st.sidebar.text_input(
        "Search ticker symbol",
        value=preset,
        help="Examples: AAPL, MSFT, TSLA, RELIANCE.NS, TCS.NS, ^NSEI",
    )
    ticker = normalize_ticker(typed) or preset

    st.sidebar.markdown("---")
    
    # Quick Refresh Action
    if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

    st.sidebar.markdown("---")
    mode = st.sidebar.radio("Timeframe mode", ["Preset range", "Custom dates"], index=0)

    period_label = "1Y"
    start_date = end_date = None
    if mode == "Preset range":
        period_label = st.sidebar.select_slider(
            "Range", options=list(PERIOD_MAP.keys()), value="1Y"
        )
    else:
        today = dt.date.today()
        default_start = today - dt.timedelta(days=365)
        start_date = st.sidebar.date_input("Start date", value=default_start, max_value=today)
        end_date = st.sidebar.date_input("End date", value=today, max_value=today)

    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📊 Chart options")
    chart_type = st.sidebar.radio("Chart type", ["Candlestick", "Line", "Area"], index=0)
    theme_name = st.sidebar.selectbox("Chart theme", list(CHART_THEMES.keys()), index=0)
    show_sma20 = st.sidebar.checkbox("SMA 20", value=True)
    show_sma50 = st.sidebar.checkbox("SMA 50", value=True)
    show_ema = st.sidebar.checkbox("EMA 20", value=False)
    show_volume = st.sidebar.checkbox("Volume", value=True)
    rsi_window = st.sidebar.slider("RSI period", min_value=5, max_value=30, value=14)

    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🆚 Comparison")
    compare_tickers = st.sidebar.multiselect(
        "Compare tickers",
        options=sorted(set(POPULAR_TICKERS + [ticker])),
        default=[ticker, "MSFT"] if ticker != "MSFT" else ["MSFT", "AAPL"],
    )

    if st.sidebar.button("🧹 Clear cache & refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.sidebar.caption("Data: Yahoo Finance via API · cached 5 min")

    return {
        "ticker": ticker,
        "mode": mode,
        "period_label": period_label,
        "start_date": start_date,
        "end_date": end_date,
        "chart_type": chart_type,
        "template": CHART_THEMES[theme_name],
        "show_sma20": show_sma20,
        "show_sma50": show_sma50,
        "show_ema": show_ema,
        "show_volume": show_volume,
        "rsi_window": rsi_window,
        "compare_tickers": compare_tickers,
    }


# --------------------------------------------------------------------------- #
# Charts
# --------------------------------------------------------------------------- #
def build_price_chart(df: pd.DataFrame, cfg: dict, ticker: str) -> go.Figure:
    rows = 2 if cfg["show_volume"] else 1
    row_heights = [0.75, 0.25] if rows == 2 else [1.0]
    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=row_heights,
    )

    if cfg["chart_type"] == "Candlestick" and {"Open", "High", "Low"}.issubset(df.columns):
        fig.add_trace(
            go.Candlestick(
                x=df.index,
                open=df["Open"],
                high=df["High"],
                low=df["Low"],
                close=df["Close"],
                name=ticker,
                increasing_line_color=UP_COLOR,
                decreasing_line_color=DOWN_COLOR,
            ),
            row=1,
            col=1,
        )
    else:
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=df["Close"],
                name=f"{ticker} Close",
                mode="lines",
                line=dict(color=UP_COLOR, width=2),
                fill="tozeroy" if cfg["chart_type"] == "Area" else None,
            ),
            row=1,
            col=1,
        )

    overlays = []
    if cfg["show_sma20"]:
        overlays.append(("SMA_20", "#42a5f5"))
    if cfg["show_sma50"]:
        overlays.append(("SMA_50", "#ffb300"))
    if cfg["show_ema"]:
        overlays.append(("EMA_20", "#ab47bc"))

    for column, color in overlays:
        if column in df.columns and df[column].notna().any():
            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df[column],
                    name=column.replace("_", " "),
                    mode="lines",
                    line=dict(color=color, width=1.5),
                ),
                row=1,
                col=1,
            )

    if cfg["show_volume"] and "Volume" in df.columns:
        colors = [
            UP_COLOR if close >= open_ else DOWN_COLOR
            for close, open_ in zip(df["Close"], df.get("Open", df["Close"]))
        ]
        fig.add_trace(
            go.Bar(x=df.index, y=df["Volume"], name="Volume", marker_color=colors, opacity=0.55),
            row=2,
            col=1,
        )
        fig.update_yaxes(title_text="Volume", row=2, col=1)

    fig.update_layout(
        template=cfg["template"],
        height=620,
        margin=dict(l=10, r=10, t=90, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0),
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        title=dict(text=f"{ticker} · {cfg['chart_type']} chart", y=0.97, yanchor="top"),
    )
    fig.update_yaxes(title_text="Price", row=1, col=1)
    return fig


def build_rsi_chart(df: pd.DataFrame, template: str, window: int) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["RSI"],
            name=f"RSI ({window})",
            mode="lines",
            line=dict(color="#29b6f6", width=2),
        )
    )
    fig.add_hline(y=70, line_dash="dash", line_color=DOWN_COLOR, annotation_text="Overbought 70")
    fig.add_hline(y=30, line_dash="dash", line_color=UP_COLOR, annotation_text="Oversold 30")
    fig.update_layout(
        template=template,
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        yaxis=dict(range=[0, 100], title="RSI"),
        title=f"Relative Strength Index ({window})",
        hovermode="x unified",
    )
    return fig


def build_macd_chart(df: pd.DataFrame, template: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df["MACD_HIST"],
            name="Histogram",
            marker_color=["#00c853" if v >= 0 else "#ff5252" for v in df["MACD_HIST"].fillna(0)],
            opacity=0.6,
        )
    )
    fig.add_trace(
        go.Scatter(x=df.index, y=df["MACD"], name="MACD", line=dict(color="#42a5f5", width=2))
    )
    fig.add_trace(
        go.Scatter(
            x=df.index, y=df["MACD_SIGNAL"], name="Signal", line=dict(color="#ffb300", width=2)
        )
    )
    fig.update_layout(
        template=template,
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        title="MACD (12, 26, 9)",
        hovermode="x unified",
    )
    return fig


def build_comparison_chart(closes: pd.DataFrame, template: str) -> go.Figure:
    normalized = closes.divide(closes.iloc[0]).multiply(100.0)
    fig = go.Figure()
    for column in normalized.columns:
        fig.add_trace(
            go.Scatter(
                x=normalized.index, y=normalized[column], name=column, mode="lines",
                line=dict(width=2),
            )
        )
    fig.add_hline(y=100, line_dash="dot", line_color="gray")
    fig.update_layout(
        template=template,
        height=520,
        margin=dict(l=10, r=10, t=90, b=10),
        title=dict(text="Normalized performance (start = 100)", y=0.97, yanchor="top"),
        yaxis_title="Indexed value",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0),
    )
    return fig


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def render_header(ticker: str, info: dict) -> None:
    name = info.get("longName") or info.get("shortName") or ticker
    exchange = info.get("exchange") or "—"
    sector = info.get("sector") or "—"
    st.markdown(
        f"""
        <div class="app-header">
          <h1>📈 {APP_TITLE}</h1>
          <p><strong>{name}</strong> ({ticker}) · {exchange} · {sector}
          · updated {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("⚡ *Data source: Yahoo Finance API (15-minute exchange delay apply during trading hours)*")


def _dividend_yield_pct(info: dict, price: float) -> float | None:
    """Normalise dividend yield to a percentage across yfinance versions."""
    rate = info.get("dividendRate")
    if isinstance(rate, (int, float)) and price:
        return float(rate) / float(price) * 100

    raw = info.get("dividendYield")
    if not isinstance(raw, (int, float)):
        return None
    raw = float(raw)
    return raw * 100 if 0 < raw < 0.05 else raw


def render_metrics(df: pd.DataFrame, info: dict) -> None:
    currency_code = info.get("currency") or ""
    symbol_map = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£"}
    cur = symbol_map.get(currency_code, "")

    last = df.iloc[-1]
    prev_close = float(df["Close"].iloc[-2]) if len(df) > 1 else float(last["Close"])
    price = float(last["Close"])
    change = price - prev_close
    change_pct = (change / prev_close * 100) if prev_close else 0.0

    day_high = info.get("dayHigh", last.get("High"))
    day_low = info.get("dayLow", last.get("Low"))
    week52_high = info.get("fiftyTwoWeekHigh") or df["Close"].tail(252).max()
    week52_low = info.get("fiftyTwoWeekLow") or df["Close"].tail(252).min()

    dividend_yield = _dividend_yield_pct(info, price)

    row1 = st.columns(4)
    row1[0].metric("Current price", price_text(price, cur), f"{change:+.2f} ({change_pct:+.2f}%)")
    row1[1].metric("Day high", price_text(day_high, cur))
    row1[2].metric("Day low", price_text(day_low, cur))
    row1[3].metric("Volume", human_number(last.get("Volume")))

    row2 = st.columns(4)
    row2[0].metric("52-week high", price_text(week52_high, cur))
    row2[1].metric("52-week low", price_text(week52_low, cur))
    row2[2].metric("Market cap", human_number(info.get("marketCap"), cur))
    row2[3].metric(
        "PE (trailing)",
        f"{info['trailingPE']:.2f}" if isinstance(info.get("trailingPE"), (int, float)) else "N/A",
    )

    row3 = st.columns(4)
    row3[0].metric(
        "Dividend yield",
        f"{dividend_yield:.2f}%" if isinstance(dividend_yield, (int, float)) else "N/A",
    )
    row3[1].metric(
        "Beta", f"{info['beta']:.2f}" if isinstance(info.get("beta"), (int, float)) else "N/A"
    )
    row3[2].metric("Avg volume", human_number(info.get("averageVolume")))
    period_return = (price / float(df["Close"].iloc[0]) - 1) * 100 if len(df) > 1 else 0.0
    row3[3].metric("Period return", pct_text(period_return))

    badge_class = "badge-up" if change_pct >= 0 else "badge-down"
    arrow = "▲" if change_pct >= 0 else "▼"
    st.markdown(
        f'<span class="badge {badge_class}">{arrow} {change_pct:+.2f}% vs previous close</span>',
        unsafe_allow_html=True,
    )


def render_company(info: dict, ticker: str) -> None:
    if not info:
        st.info("Company metadata is unavailable for this symbol right now.")
        return
    website = info.get("website")
    summary = info.get("longBusinessSummary") or "No business summary available."
    st.markdown(
        f"""
        <div class="company-card">
          <strong>{info.get('longName', ticker)}</strong><br/>
          Sector: {info.get('sector', '—')} · Industry: {info.get('industry', '—')}<br/>
          Country: {info.get('country', '—')} · Currency: {info.get('currency', '—')}<br/>
          {f'Website: <a href="{website}" target="_blank">{website}</a><br/>' if website else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("Business summary"):
        st.write(summary)


def render_comparison(cfg: dict) -> None:
    tickers = tuple(cfg["compare_tickers"])
    if len(tickers) < 2:
        st.info("Pick at least two tickers in the sidebar to compare performance.")
        return
    try:
        closes = fetch_multiple_closes(tickers, cfg["period_label"])
    except DataError as exc:
        st.error(str(exc))
        return

    failed = closes.attrs.get("failed") or []
    if failed:
        st.warning(f"Skipped (no data): {', '.join(failed)}")

    st.plotly_chart(build_comparison_chart(closes, cfg["template"]), use_container_width=True)

    stats = pd.DataFrame(
        {
            "Start": closes.iloc[0].round(2),
            "Latest": closes.iloc[-1].round(2),
            "Return %": ((closes.iloc[-1] / closes.iloc[0] - 1) * 100).round(2),
            "Volatility % (daily σ)": (closes.pct_change().std() * 100).round(2),
        }
    )
    st.dataframe(stats, use_container_width=True)
    st.download_button(
        "⬇️ Download comparison CSV",
        data=to_csv_bytes(closes),
        file_name=f"comparison_{'_'.join(closes.columns)}.csv",
        mime="text/csv",
    )


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    inject_css()
    cfg = sidebar_controls()
    ticker = cfg["ticker"]

    try:
        with st.spinner(f"Loading market data for {ticker}…"):
            if cfg["mode"] == "Custom dates":
                raw = fetch_history_by_dates(ticker, cfg["start_date"], cfg["end_date"])
            else:
                raw = fetch_history(ticker, cfg["period_label"])
    except DataError as exc:
        st.error(f"❌ {exc}")
        st.stop()
        return

    info = fetch_company_info(ticker)
    data = add_all_indicators(raw, sma_windows=(20, 50), ema_window=20, rsi_window=cfg["rsi_window"])
    if data.empty:
        st.error("❌ Data could not be processed for this symbol.")
        st.stop()
        return

    render_header(ticker, info)
    render_metrics(data, info)
    st.markdown("")

    tab_chart, tab_tech, tab_compare, tab_data, tab_about, tab_profile = st.tabs(
        ["📊 Price chart", "🧮 Technicals", "🆚 Compare", "🗂️ Data & export", "ℹ️ Company","👨🏻‍💻 Developer Profile"]
    )

    with tab_chart:
        st.plotly_chart(build_price_chart(data, cfg, ticker), use_container_width=True)

    with tab_tech:
        if data["RSI"].notna().any():
            st.plotly_chart(
                build_rsi_chart(data, cfg["template"], cfg["rsi_window"]), use_container_width=True
            )
            latest_rsi = float(data["RSI"].dropna().iloc[-1])
            verdict = (
                "Overbought" if latest_rsi > 70 else "Oversold" if latest_rsi < 30 else "Neutral"
            )
            st.caption(f"Latest RSI: {latest_rsi:.2f} → {verdict}")
        else:
            st.info("Not enough data points to compute RSI for this timeframe.")

        if data["MACD"].notna().any():
            st.plotly_chart(build_macd_chart(data, cfg["template"]), use_container_width=True)

    with tab_compare:
        render_comparison(cfg)

    with tab_data:
        st.dataframe(data.tail(300).round(4), use_container_width=True, height=460)
        col1, col2 = st.columns(2)
        col1.download_button(
            "⬇️ Download full history (CSV)",
            data=to_csv_bytes(data),
            file_name=f"{ticker}_history.csv",
            mime="text/csv",
            use_container_width=True,
        )
        col2.download_button(
            "⬇️ Download OHLCV only (CSV)",
            data=to_csv_bytes(raw),
            file_name=f"{ticker}_ohlcv.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption(f"{len(data):,} rows · {data.index.min():%Y-%m-%d} → {data.index.max():%Y-%m-%d}")

    with tab_about:
        render_company(info, ticker)

    with tab_profile:
        st.markdown("### 👨‍💻 Python Intern Developer Profile")
        
        # Split into two columns inside Streamlit
        col_photo, col_info = st.columns([1, 3], gap="medium")
        
        with col_photo:
            # Updated file extension to .png
            st.image("developer.png", caption="Guruprasad M Kotagunasimath", use_container_width=True)
            
        with col_info:
            # Details panel on the right
            st.markdown(
                """
                <div style="padding: 10px;">
                  <h2 style="margin-top:0;">Guruprasad M Kotagunasimath</h2>
                  <p><strong>Role:</strong> Python Web Developer Intern</p>
                  <p><strong>Organization:</strong> Codec Technologies</p>
                  <p><strong>Project Name:</strong> Real-Time Stock Market Dashboard (Project #4)</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")
        st.markdown(
            """
            <div class="company-card">
              <h4>🛠️ Technologies & Stack Used:</h4>
              <ul>
                <li><strong>Streamlit:</strong> Interactive web dashboard framework and responsive UI components.</li>
                <li><strong>Pandas:</strong> Data processing, OHLCV normalization, moving averages, and technical indicators (RSI, MACD).</li>
                <li><strong>Plotly:</strong> Dynamic candlestick, line, area, and volume charts.</li>
                <li><strong>Requests API:</strong> Asynchronous live financial market data fetching with fallback error handling.</li>
              </ul>
              <hr style="border: 0.5px solid #333; margin: 15px 0;"/>
              <h4>✨ Key Features Delivered:</h4>
              <ul>
                <li>Live price tracking with color-coded daily gain/loss indicators.</li>
                <li>Technical analysis tools (SMA 20/50, EMA 20, RSI, MACD).</li>
                <li>Multi-stock performance comparison and relative indexing.</li>
                <li>CSV dataset export functionality for historical financial data.</li>
              </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.caption(
        "Built with Streamlit · Pandas · Plotly · Requests API. "
        "Market data is delayed and provided for educational purposes only — not investment advice."
    )


if __name__ == "__main__":
    main()
