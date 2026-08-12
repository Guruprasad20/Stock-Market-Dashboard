# 📈 Real-Time Stock Market Dashboard

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.41-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Plotly](https://img.shields.io/badge/Plotly-5.24-3F4F75?logo=plotly&logoColor=white)](https://plotly.com/python/)
[![yfinance](https://img.shields.io/badge/Data-Yahoo%20Finance-6001D2)](https://pypi.org/project/yfinance/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](#-license)

An interactive web dashboard that tracks, analyzes and visualizes near-real-time stock
market data, technical indicators and company fundamentals — built with **Streamlit**,
**Pandas**, **Plotly** and **yfinance**.

---

## ✨ Features

| Area | What it does |
| --- | --- |
| **Live data** | Pulls near-real-time OHLCV prices, volume and company metadata from Yahoo Finance (`yfinance`), with an optional Finnhub REST quote helper via `requests`. |
| **Charts** | Candlestick / Line / Area charts with timeframes **1D, 5D, 1M, 6M, 1Y, 5Y, MAX** plus custom date ranges. |
| **Indicators** | SMA-20, SMA-50, EMA-20 overlays, volume bars, RSI (configurable period) and MACD (12/26/9). |
| **Metrics** | Current price, day high/low, 52-week high/low, market cap, trailing PE, dividend yield, beta, average volume and period return — as metric cards with green/red change badges. |
| **Comparison** | Normalized return curves (start = 100) across multiple tickers plus a return/volatility table. |
| **Search & presets** | Free-text ticker search with popular presets (AAPL, MSFT, GOOGL, TSLA, NVDA, RELIANCE.NS, TCS.NS, ^NSEI…). |
| **Theming** | Dark/light/seaborn/ggplot chart themes plus a custom Streamlit theme and CSS. |
| **Export** | One-click CSV download of the full indicator dataset, raw OHLCV, or comparison series. |
| **Performance** | All network calls wrapped in `@st.cache_data(ttl=300)` to stay inside free API rate limits. |
| **Resilience** | Graceful handling of invalid tickers, empty responses, API downtime and network failures. |

---

## 🗂️ Project structure

```text
stock-dashboard/
├── .streamlit/
│   └── config.toml         # Streamlit theme & server config
├── assets/
│   └── style.css           # Custom CSS for a polished UI
├── utils/
│   ├── __init__.py
│   ├── data_loader.py      # API fetching, caching, cleaning
│   └── indicators.py       # SMA, EMA, RSI, MACD math
├── app.py                  # Main Streamlit UI + logic
├── requirements.txt
├── create_zip.py           # Packages the repo into stock_market_dashboard.zip
├── .gitignore
└── README.md
```

---

## 🚀 Installation

```bash
# 1. Clone
git clone https://github.com/<your-username>/stock-dashboard.git
cd stock-dashboard

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the dashboard
streamlit run app.py
```

The app opens at <http://localhost:8501>.

---

## 🔑 Optional: Finnhub API key

Yahoo Finance needs no key. To additionally use the Finnhub quote helper
(`utils/data_loader.fetch_finnhub_quote`), create `.streamlit/secrets.toml`:

```toml
FINNHUB_API_KEY = "your_free_finnhub_key"
```

Then read it in code with `st.secrets["FINNHUB_API_KEY"]`. This file is git-ignored.

---

## 🧭 Usage tips

- **Indian equities** need an exchange suffix: `RELIANCE.NS`, `TCS.NS`, `SBIN.BO`.
- **Indices** use a caret: `^NSEI` (Nifty 50), `^GSPC` (S&P 500).
- Intraday ranges (1D/5D) only return data during/after market hours.
- Hit **🔄 Clear cache & refresh** in the sidebar to force fresh API data.

---

## 📦 Packaging for submission

```bash
python create_zip.py
# -> stock_market_dashboard.zip in the project root
```

---

## ☁️ Deploy on Streamlit Community Cloud

1. Push this repo to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
3. Select the repo, branch and `app.py` as the entry point → **Deploy**.

---

## 🧪 Tech stack

`Python 3.10+` · `Streamlit` · `Pandas` · `NumPy` · `Plotly` · `yfinance` · `Requests`

---

## ⚠️ Disclaimer

Market data is delayed and provided for educational purposes only. This project is not
investment advice.

## 📄 License

Released under the MIT License.
