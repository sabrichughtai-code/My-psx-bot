"""
Simple multi-timeframe technical + support/resistance + lightweight Elliott-style swing detection.
Pure pandas + ta library (free).
"""
from __future__ import annotations
from typing import Dict, List, Any, Optional
import numpy as np
import pandas as pd

try:
    import ta
    HAS_TA = True
except Exception:
    HAS_TA = False


def _safe_float(x, default=None):
    try:
        v = float(x)
        if np.isnan(v) or np.isinf(v):
            return default
        return v
    except Exception:
        return default


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "Close" not in df.columns:
        return df
    d = df.copy()
    close = d["Close"]
    high = d["High"] if "High" in d.columns else close
    low = d["Low"] if "Low" in d.columns else close

    d["SMA20"] = close.rolling(20).mean()
    d["SMA50"] = close.rolling(50).mean()
    d["SMA200"] = close.rolling(200).mean()
    d["EMA20"] = close.ewm(span=20, adjust=False).mean()
    d["EMA50"] = close.ewm(span=50, adjust=False).mean()

    if HAS_TA:
        try:
            d["RSI"] = ta.momentum.RSIIndicator(close, window=14).rsi()
            macd = ta.trend.MACD(close)
            d["MACD"] = macd.macd()
            d["MACD_signal"] = macd.macd_signal()
            d["MACD_hist"] = macd.macd_diff()
            bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
            d["BB_high"] = bb.bollinger_hband()
            d["BB_low"] = bb.bollinger_lband()
            d["ATR"] = ta.volatility.AverageTrueRange(high, low, close, window=14).average_true_range()
        except Exception:
            pass
    else:
        # fallback RSI
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        d["RSI"] = 100 - (100 / (1 + rs))

    return d


def find_support_resistance(df: pd.DataFrame, lookback: int = 60, n_levels: int = 3) -> Dict[str, List[float]]:
    """Pivot-based S/R on recent data."""
    if df is None or len(df) < 20 or "Close" not in df.columns:
        return {"support": [], "resistance": []}
    d = df.tail(lookback).copy()
    closes = d["Close"].values
    highs = d["High"].values if "High" in d.columns else closes
    lows = d["Low"].values if "Low" in d.columns else closes

    # simple local pivots
    pivots_high = []
    pivots_low = []
    for i in range(2, len(closes) - 2):
        if highs[i] >= highs[i-1] and highs[i] >= highs[i-2] and highs[i] >= highs[i+1] and highs[i] >= highs[i+2]:
            pivots_high.append(highs[i])
        if lows[i] <= lows[i-1] and lows[i] <= lows[i-2] and lows[i] <= lows[i+1] and lows[i] <= lows[i+2]:
            pivots_low.append(lows[i])

    last = float(closes[-1])
    supports = sorted([p for p in pivots_low if p < last], reverse=True)[:n_levels]
    resistances = sorted([p for p in pivots_high if p > last])[:n_levels]

    # also classic Fibonacci from recent swing
    if len(closes) > 10:
        recent_high = float(np.max(highs[-40:]))
        recent_low = float(np.min(lows[-40:]))
        diff = recent_high - recent_low
        if diff > 0:
            fibs = [recent_low + diff * r for r in (0.236, 0.382, 0.5, 0.618, 0.786)]
            for f in fibs:
                if f < last and (not supports or abs(f - supports[0]) / last > 0.005):
                    supports.append(f)
                if f > last and (not resistances or abs(f - resistances[0]) / last > 0.005):
                    resistances.append(f)
            supports = sorted(supports, reverse=True)[:n_levels]
            resistances = sorted(resistances)[:n_levels]

    return {
        "support": [round(s, 2) for s in supports],
        "resistance": [round(r, 2) for r in resistances],
    }


def detect_trend(df: pd.DataFrame) -> str:
    if df is None or len(df) < 30 or "Close" not in df.columns:
        return "Neutral"
    d = add_indicators(df)
    last = d.iloc[-1]
    close = _safe_float(last.get("Close"))
    sma20 = _safe_float(last.get("SMA20"))
    sma50 = _safe_float(last.get("SMA50"))
    ema20 = _safe_float(last.get("EMA20"))
    rsi = _safe_float(last.get("RSI"), 50)

    score = 0
    if close and sma20 and close > sma20:
        score += 1
    if close and sma50 and close > sma50:
        score += 1
    if sma20 and sma50 and sma20 > sma50:
        score += 1
    if ema20 and close and close > ema20:
        score += 1
    if rsi and rsi > 55:
        score += 1
    elif rsi and rsi < 45:
        score -= 1

    if score >= 3:
        return "Bullish"
    if score <= 1:
        return "Bearish"
    return "Neutral / Sideways"


def simple_elliott_bias(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Very lightweight swing structure (not full Elliott Wave).
    Looks for higher-highs / higher-lows or lower-highs / lower-lows.
    """
    if df is None or len(df) < 40:
        return {"bias": "Insufficient data", "note": ""}
    d = df.tail(60).copy()
    closes = d["Close"].values
    # find rough swings with 5-bar filter
    swings = []
    for i in range(5, len(closes) - 5):
        if closes[i] == max(closes[i-5:i+6]):
            swings.append(("H", i, closes[i]))
        if closes[i] == min(closes[i-5:i+6]):
            swings.append(("L", i, closes[i]))
    swings = swings[-6:]  # last few
    if len(swings) < 4:
        return {"bias": "Unclear", "note": "Not enough clear swings"}

    highs = [s for s in swings if s[0] == "H"]
    lows = [s for s in swings if s[0] == "L"]
    hh = len(highs) >= 2 and highs[-1][2] > highs[-2][2]
    hl = len(lows) >= 2 and lows[-1][2] > lows[-2][2]
    lh = len(highs) >= 2 and highs[-1][2] < highs[-2][2]
    ll = len(lows) >= 2 and lows[-1][2] < lows[-2][2]

    if hh and hl:
        return {"bias": "Bullish structure (HH + HL)", "note": "Looks like impulsive / corrective up sequence"}
    if lh and ll:
        return {"bias": "Bearish structure (LH + LL)", "note": "Looks like impulsive / corrective down sequence"}
    return {"bias": "Mixed / Range", "note": "No clear impulsive sequence"}


def full_analysis(df: pd.DataFrame, symbol: str = "") -> Dict[str, Any]:
    if df is None or df.empty:
        return {"error": "No data"}
    d = add_indicators(df)
    last = d.iloc[-1]
    sr = find_support_resistance(d)
    trend = detect_trend(d)
    elliott = simple_elliott_bias(d)
    atr = _safe_float(last.get("ATR"), 0) or (_safe_float(last.get("Close"), 0) * 0.015)
    close = _safe_float(last.get("Close"), 0)

    return {
        "symbol": symbol,
        "last_close": round(close, 2) if close else None,
        "trend": trend,
        "rsi": round(_safe_float(last.get("RSI"), 0), 1),
        "sma20": round(_safe_float(last.get("SMA20"), 0), 2),
        "sma50": round(_safe_float(last.get("SMA50"), 0), 2),
        "support": sr["support"],
        "resistance": sr["resistance"],
        "elliott": elliott,
        "atr": round(atr, 2) if atr else None,
        "df": d,
    }


def multi_timeframe_summary(daily_df: pd.DataFrame) -> Dict[str, str]:
    """Approximate higher TFs from daily by resampling."""
    if daily_df is None or daily_df.empty or "Date" not in daily_df.columns:
        return {"Daily": "N/A", "Weekly": "N/A", "Monthly": "N/A"}
    d = daily_df.set_index("Date").sort_index()
    out = {}
    out["Daily"] = detect_trend(d.reset_index())
    try:
        weekly = d.resample("W").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        out["Weekly"] = detect_trend(weekly.reset_index())
    except Exception:
        out["Weekly"] = "N/A"
    try:
        monthly = d.resample("ME").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        out["Monthly"] = detect_trend(monthly.reset_index())
    except Exception:
        out["Monthly"] = "N/A"
    return out
