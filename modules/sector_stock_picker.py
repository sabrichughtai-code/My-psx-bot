"""
Sector ranking + stock shortlist for scalping / intraday / swing.
Uses free psxdata + technicals. Heuristic only – not financial advice.
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional
import pandas as pd
import streamlit as st
from modules.data_fetch import (
    get_psx_sectors,
    get_kse100_constituents,
    get_stock_history,
    get_live_quote,
    get_all_tickers,
)
from modules.technical_analysis import full_analysis, multi_timeframe_summary


# Preferred liquid names often good for short-term trading on PSX
PREFERRED_LIQUID = [
    "OGDC", "PPL", "POL", "MARI", "HUBC", "ENGRO", "EFERT", "FFC", "FATIMA",
    "LUCK", "DGKC", "MLCF", "FCCL", "CHCC", "PIOC",
    "HBL", "UBL", "MCB", "MEBL", "BAFL", "BAHL", "NBP", "ABL",
    "SYS", "TRG", "AVN", "NETSOL",
    "PSO", "SNGP", "SSGC",
    "UNITY", "CNERGY", "HASCOL",
]


@st.cache_data(ttl=900, show_spinner=False)
def rank_sectors() -> pd.DataFrame:
    sectors = get_psx_sectors()
    if sectors is None or sectors.empty:
        # fallback static ranking based on common PSX drivers
        data = [
            {"sector": "Commercial Banks", "score": 78, "reason": "Rate cycle + liquidity"},
            {"sector": "Oil & Gas Exploration", "score": 75, "reason": "Oil trend + production"},
            {"sector": "Fertilizer", "score": 72, "reason": "Gas allocation + demand"},
            {"sector": "Cement", "score": 68, "reason": "Construction + export"},
            {"sector": "Power Generation", "score": 65, "reason": "Circular debt updates"},
            {"sector": "Technology & Communication", "score": 70, "reason": "Growth + exports"},
            {"sector": "Automobile Assembler", "score": 55, "reason": "Policy + demand"},
            {"sector": "Textile Composite", "score": 50, "reason": "Export orders"},
        ]
        return pd.DataFrame(data).sort_values("score", ascending=False).reset_index(drop=True)

    # Try to score from available columns
    df = sectors.copy()
    # common columns in psxdata.sectors() vary; be defensive
    score_col = None
    for c in df.columns:
        cl = c.lower()
        if "change" in cl or "pct" in cl or "perf" in cl or "return" in cl:
            score_col = c
            break
    if score_col is None:
        df["score"] = 50
    else:
        try:
            df["score"] = pd.to_numeric(df[score_col], errors="coerce").fillna(0)
            # normalize roughly to 0-100
            mx = df["score"].abs().max() or 1
            df["score"] = (df["score"] / mx * 50 + 50).clip(0, 100)
        except Exception:
            df["score"] = 50
    name_col = "sector" if "sector" in df.columns else df.columns[0]
    df = df.rename(columns={name_col: "sector"})
    df["reason"] = "Derived from latest sector snapshot"
    return df[["sector", "score", "reason"]].sort_values("score", ascending=False).head(12).reset_index(drop=True)


def build_trade_plan(analysis: Dict[str, Any], style: str) -> Dict[str, Any]:
    close = analysis.get("last_close") or 0
    atr = analysis.get("atr") or (close * 0.015 if close else 1)
    supports = analysis.get("support") or []
    resistances = analysis.get("resistance") or []
    trend = analysis.get("trend", "Neutral")

    if style == "scalping":
        risk = max(atr * 0.4, close * 0.004)
        reward = risk * 1.5
        entry = close
        stop = round(entry - risk, 2) if trend != "Bearish" else round(entry + risk, 2)
        target = round(entry + reward, 2) if trend != "Bearish" else round(entry - reward, 2)
        note = "Tight risk. Prefer high volume first 60-90 min."
    elif style == "intraday":
        risk = max(atr * 0.7, close * 0.008)
        reward = risk * 2.0
        entry = close
        if supports:
            entry = round((close + supports[0]) / 2, 2) if trend == "Bullish" else close
        stop = round(min(supports[0] * 0.995, entry - risk) if supports else entry - risk, 2)
        target = round(resistances[0] if resistances else entry + reward, 2)
        note = "Use opening range + volume confirmation. Exit before close."
    else:  # swing
        risk = max(atr * 1.5, close * 0.02)
        reward = risk * 2.5
        entry = supports[0] if supports else close
        stop = round(entry - risk, 2)
        target = round(resistances[-1] if resistances else entry + reward, 2)
        note = "Hold 2-10 sessions. Trail stop after 1R."

    side = "LONG" if trend != "Bearish" else "SHORT / Avoid"
    return {
        "style": style,
        "side": side,
        "entry": round(entry, 2),
        "stop": stop,
        "target": target,
        "risk_reward": "1:1.5+" if style == "scalping" else ("1:2" if style == "intraday" else "1:2.5+"),
        "note": note,
    }


@st.cache_data(ttl=1200, show_spinner="Analysing stocks for shortlist…")
def generate_stock_shortlist(max_stocks: int = 12) -> List[Dict[str, Any]]:
    tickers = get_all_tickers("KSE100")
    if not tickers:
        tickers = PREFERRED_LIQUID
    # prioritise liquid names
    ordered = [t for t in PREFERRED_LIQUID if t in tickers] + [t for t in tickers if t not in PREFERRED_LIQUID]
    ordered = ordered[:40]  # limit calls

    results = []
    for sym in ordered:
        try:
            hist = get_stock_history(sym, start="2024-06-01")
            if hist is None or len(hist) < 30:
                continue
            ana = full_analysis(hist, sym)
            if ana.get("error"):
                continue
            mtf = multi_timeframe_summary(hist)
            quote = get_live_quote(sym)
            sector = ""
            if quote:
                sector = str(quote.get("sector") or quote.get("Sector") or "")
            plans = {
                "scalping": build_trade_plan(ana, "scalping"),
                "intraday": build_trade_plan(ana, "intraday"),
                "swing": build_trade_plan(ana, "swing"),
            }
            # simple rank score
            score = 50
            if ana["trend"] == "Bullish":
                score += 15
            if mtf.get("Weekly") == "Bullish":
                score += 10
            if ana.get("rsi") and 40 <= ana["rsi"] <= 65:
                score += 8
            if ana.get("elliott", {}).get("bias", "").startswith("Bullish"):
                score += 10
            results.append({
                "symbol": sym,
                "sector": sector or "N/A",
                "last_close": ana.get("last_close"),
                "trend": ana.get("trend"),
                "mtf": mtf,
                "rsi": ana.get("rsi"),
                "support": ana.get("support"),
                "resistance": ana.get("resistance"),
                "elliott": ana.get("elliott"),
                "plans": plans,
                "score": score,
            })
        except Exception:
            continue
        if len(results) >= max_stocks * 2:
            break

    results = sorted(results, key=lambda x: x["score"], reverse=True)[:max_stocks]
    return results
