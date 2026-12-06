"""
Free data fetchers for oil, global indexes, and PSX.
Uses yfinance + psxdata (both free, no API key).
"""
from __future__ import annotations
import datetime as dt
from typing import Dict, List, Optional, Tuple
import pandas as pd
import yfinance as yf
import streamlit as st

try:
    import psxdata
    HAS_PSXDATA = True
except Exception:
    HAS_PSXDATA = False


# ---------- Oil & Global ----------
OIL_TICKERS = {
    "Brent": "BZ=F",
    "WTI": "CL=F",
    "Natural Gas": "NG=F",
}

US_INDEXES = {
    "S&P 500": "^GSPC",
    "Dow Jones": "^DJI",
    "Nasdaq": "^IXIC",
}

ASIA_INDEXES = {
    "Nikkei 225": "^N225",
    "Hang Seng": "^HSI",
    "Shanghai": "000001.SS",
    "Sensex": "^BSESN",
}


@st.cache_data(ttl=300, show_spinner=False)
def fetch_yahoo_history(ticker: str, period: str = "1mo", interval: str = "1d") -> pd.DataFrame:
    try:
        t = yf.Ticker(ticker)
        df = t.history(period=period, interval=interval, auto_adjust=True)
        if df is None or df.empty:
            return pd.DataFrame()
        df = df.reset_index()
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def get_oil_and_indexes() -> Dict[str, dict]:
    result = {"oil": {}, "us": {}, "asia": {}}
    for name, tkr in OIL_TICKERS.items():
        df = fetch_yahoo_history(tkr, period="3mo")
        if not df.empty:
            last = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else last
            chg = float(last["Close"] - prev["Close"])
            pct = (chg / float(prev["Close"]) * 100) if prev["Close"] else 0.0
            # simple trend
            ma20 = df["Close"].tail(20).mean() if len(df) >= 20 else last["Close"]
            trend = "Bullish" if last["Close"] > ma20 else "Bearish"
            result["oil"][name] = {
                "price": round(float(last["Close"]), 2),
                "change": round(chg, 2),
                "pct": round(pct, 2),
                "trend": trend,
                "df": df,
            }
    for name, tkr in US_INDEXES.items():
        df = fetch_yahoo_history(tkr, period="3mo")
        if not df.empty:
            last = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else last
            chg = float(last["Close"] - prev["Close"])
            pct = (chg / float(prev["Close"]) * 100) if prev["Close"] else 0.0
            ma20 = df["Close"].tail(20).mean() if len(df) >= 20 else last["Close"]
            trend = "Bullish" if last["Close"] > ma20 else "Bearish"
            result["us"][name] = {
                "price": round(float(last["Close"]), 2),
                "change": round(chg, 2),
                "pct": round(pct, 2),
                "trend": trend,
                "df": df,
            }
    for name, tkr in ASIA_INDEXES.items():
        df = fetch_yahoo_history(tkr, period="3mo")
        if not df.empty:
            last = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else last
            chg = float(last["Close"] - prev["Close"])
            pct = (chg / float(prev["Close"]) * 100) if prev["Close"] else 0.0
            ma20 = df["Close"].tail(20).mean() if len(df) >= 20 else last["Close"]
            trend = "Bullish" if last["Close"] > ma20 else "Bearish"
            result["asia"][name] = {
                "price": round(float(last["Close"]), 2),
                "change": round(chg, 2),
                "pct": round(pct, 2),
                "trend": trend,
                "df": df,
            }
    return result


# ---------- PSX via psxdata ----------
@st.cache_data(ttl=600, show_spinner=False)
def get_kse100_constituents() -> pd.DataFrame:
    if not HAS_PSXDATA:
        return pd.DataFrame()
    try:
        df = psxdata.indices("KSE100")
        return df if isinstance(df, pd.DataFrame) else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def get_psx_sectors() -> pd.DataFrame:
    if not HAS_PSXDATA:
        return pd.DataFrame()
    try:
        return psxdata.sectors()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def get_stock_history(symbol: str, start: str = "2024-01-01", end: Optional[str] = None) -> pd.DataFrame:
    if not HAS_PSXDATA:
        return pd.DataFrame()
    try:
        if end is None:
            end = dt.date.today().isoformat()
        df = psxdata.stocks(symbol, start=start, end=end)
        if df is None or df.empty:
            return pd.DataFrame()
        # normalize columns
        cols = {c.lower(): c for c in df.columns}
        rename = {}
        for want in ["date", "open", "high", "low", "close", "volume"]:
            for k, v in cols.items():
                if want in k:
                    rename[v] = want.capitalize() if want != "date" else "Date"
        df = df.rename(columns=rename)
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
            df = df.sort_values("Date").reset_index(drop=True)
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def get_live_quote(symbol: str) -> dict:
    if not HAS_PSXDATA:
        return {}
    try:
        q = psxdata.quote(symbol)
        if q is None or (hasattr(q, "empty") and q.empty):
            return {}
        if isinstance(q, pd.DataFrame):
            row = q.iloc[0].to_dict()
        else:
            row = dict(q)
        return row
    except Exception:
        return {}


@st.cache_data(ttl=600, show_spinner=False)
def get_all_tickers(index: Optional[str] = "KSE100") -> List[str]:
    if not HAS_PSXDATA:
        return []
    try:
        if index:
            return list(psxdata.tickers(index=index))
        return list(psxdata.tickers())
    except Exception:
        return []


def is_psx_market_open() -> bool:
    """Rough check: Mon-Fri 09:30-15:30 PKT."""
    import pytz
    pk = pytz.timezone("Asia/Karachi")
    now = dt.datetime.now(pk)
    if now.weekday() >= 5:
        return False
    t = now.time()
    return dt.time(9, 30) <= t <= dt.time(15, 30)
