"""
PSX Advisor Bot – Free Streamlit Dashboard
Oil / Global indexes | News (Important + Breaking) | KSE-100 technicals |
Hottest sectors | Stock shortlist with entry/exit plans
"""
from __future__ import annotations
import datetime as dt
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import pytz

from modules.data_fetch import (
    get_oil_and_indexes,
    get_stock_history,
    is_psx_market_open,
    HAS_PSXDATA,
)
from modules.news_analyzer import fetch_all_news, classify_news
from modules.technical_analysis import full_analysis, multi_timeframe_summary, add_indicators
from modules.sector_stock_picker import rank_sectors, generate_stock_shortlist
from modules.alerts import send_gmail_alert, format_breaking_message

# ---------- Page config ----------
st.set_page_config(
    page_title="PSX Advisor Bot",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container {padding-top: 1.2rem;}
    .stMetric {background: #0e1117; border-radius: 8px; padding: 8px;}
    div[data-testid="stTabs"] button {font-size: 0.95rem;}
</style>
""", unsafe_allow_html=True)

pk_tz = pytz.timezone("Asia/Karachi")
now_pk = dt.datetime.now(pk_tz)

# ---------- Sidebar ----------
with st.sidebar:
    st.title("📈 PSX Advisor")
    st.caption(f"Pakistan time: {now_pk.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    market_open = is_psx_market_open()
    if market_open:
        st.success("PSX Market: OPEN")
    else:
        st.info("PSX Market: CLOSED")
    st.markdown("---")
    st.subheader("Refresh")
    auto = st.checkbox("Auto-refresh every 3 min", value=False)
    if st.button("🔄 Refresh all data now"):
        st.cache_data.clear()
        st.rerun()
    st.markdown("---")
    st.subheader("Email alerts (free Gmail)")
    with st.expander("Setup Gmail alert"):
        st.markdown(
            "1. Enable 2-Step Verification on your Google account\n"
            "2. Create an **App Password** (Google Account → Security → App passwords)\n"
            "3. Paste below. Never share this password."
        )
        gmail_user = st.text_input("Your Gmail", placeholder="you@gmail.com")
        gmail_pass = st.text_input("App Password", type="password")
        alert_to = st.text_input("Send alerts to", value=gmail_user or "")
        if st.button("Send test email"):
            ok, msg = send_gmail_alert(
                alert_to or gmail_user,
                "PSX Advisor – Test",
                "Test alert from your PSX Advisor bot. Working.",
                gmail_user,
                gmail_pass,
            )
            if ok:
                st.success(msg)
            else:
                st.error(msg)
    st.markdown("---")
    st.caption(
        "Data: yfinance + psxdata (free). News: public RSS.\n"
        "This is **not** financial advice. Markets involve risk."
    )

if auto:
    st.markdown(
        f"""
        <script>
        setTimeout(function(){{ window.location.reload(); }}, 180000);
        </script>
        """,
        unsafe_allow_html=True,
    )

# ---------- Header ----------
st.title("PSX Advisor Bot")
st.caption(
    "Oil & global trends · Important / Breaking news · KSE-100 multi-TF analysis · "
    "Hottest sectors · High-probability stock ideas (scalp / intraday / swing)"
)

if not HAS_PSXDATA:
    st.warning(
        "`psxdata` library not available in this environment. "
        "Install with `pip install psxdata`. Oil & global data still work."
    )

# ---------- Tabs ----------
tab_oil, tab_news, tab_breaking, tab_index, tab_sectors, tab_stocks, tab_about = st.tabs(
    [
        "🌍 Oil & Global",
        "📰 Important News",
        "🚨 Breaking News",
        "📊 Index Analysis",
        "🔥 Hot Sectors",
        "🎯 Stock Ideas",
        "ℹ️ How to run",
    ]
)

# ===== 1. Oil & Global =====
with tab_oil:
    st.subheader("Oil prices & major indexes")
    with st.spinner("Fetching free market data…"):
        data = get_oil_and_indexes()

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("### Oil")
        for name, v in data.get("oil", {}).items():
            delta_color = "normal" if v["pct"] >= 0 else "inverse"
            st.metric(
                name,
                f"${v['price']}",
                f"{v['change']:+.2f} ({v['pct']:+.2f}%) · {v['trend']}",
            )
    with c2:
        st.markdown("### USA")
        for name, v in data.get("us", {}).items():
            st.metric(
                name,
                f"{v['price']:,.0f}",
                f"{v['change']:+.1f} ({v['pct']:+.2f}%) · {v['trend']}",
            )
    with c3:
        st.markdown("### Asia")
        for name, v in data.get("asia", {}).items():
            st.metric(
                name,
                f"{v['price']:,.0f}",
                f"{v['change']:+.1f} ({v['pct']:+.2f}%) · {v['trend']}",
            )

    st.markdown("---")
    st.markdown("#### Brent chart (3 months)")
    brent = data.get("oil", {}).get("Brent", {}).get("df")
    if brent is not None and not brent.empty:
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=brent["Date"],
            open=brent["Open"], high=brent["High"],
            low=brent["Low"], close=brent["Close"],
            name="Brent",
        ))
        fig.update_layout(height=380, xaxis_rangeslider_visible=False, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Brent chart unavailable right now.")

# ===== 2. Important News =====
with tab_news:
    st.subheader("Important News (PSX impact filter)")
    st.caption("National + international items scored by keywords that historically move PSX / sectors.")
    with st.spinner("Collecting free RSS news…"):
        raw = fetch_all_news()
        classified = classify_news(raw, market_open=False)  # all-day important
        important = classified["important"]

    if not important:
        st.info("No high-scoring items in the latest batch. Try refresh.")
    else:
        for it in important:
            level = it.get("impact_level", "Medium")
            color = {"High": "red", "Medium": "orange", "Low": "gray"}.get(level, "gray")
            with st.container():
                st.markdown(
                    f"**[{level}]** {it['title']}  \n"
                    f"<small>{it['source']} · {it['published_str']} · score {it['impact_score']}</small>",
                    unsafe_allow_html=True,
                )
                if it.get("summary"):
                    st.caption(it["summary"][:280] + ("…" if len(it["summary"]) > 280 else ""))
                if it.get("link"):
                    st.markdown(f"[Open article]({it['link']})")
                st.divider()

# ===== 3. Breaking News =====
with tab_breaking:
    st.subheader("Breaking News (market hours only)")
    if not market_open:
        st.warning("PSX is currently closed. Breaking tab activates during 09:30–15:30 PKT on weekdays.")
    with st.spinner("Checking latest feeds…"):
        raw = fetch_all_news()
        classified = classify_news(raw, market_open=market_open)
        breaking = classified["breaking"]

    if market_open and breaking:
        st.error(f"{len(breaking)} high-impact item(s) detected while market is open")
        for it in breaking:
            st.markdown(f"### 🚨 {it['title']}")
            st.write(f"{it['source']} · {it['published_str']}")
            if it.get("summary"):
                st.write(it["summary"][:350])
            if it.get("link"):
                st.markdown(f"[Read full]({it['link']})")
            st.divider()

        # Alert helpers
        msg = format_breaking_message(breaking)
        st.text_area("Copy for WhatsApp / SMS", msg, height=200)
        if gmail_user and gmail_pass and alert_to:
            if st.button("📧 Email me these breaking items"):
                ok, m = send_gmail_alert(
                    alert_to, "PSX Advisor – BREAKING", msg, gmail_user, gmail_pass
                )
                st.success(m) if ok else st.error(m)
    elif market_open:
        st.success("No breaking-level items in the current scan.")
    else:
        st.info("Showing highest-impact items from the last scan for reference:")
        for it in classified["important"][:8]:
            st.markdown(f"- **{it['title']}** ({it['source']}, {it['published_str']})")

# ===== 4. Index Analysis =====
with tab_index:
    st.subheader("KSE-100 & PSX Index Technical Report")
    st.caption("Support / resistance + trend on Daily / Weekly / Monthly (approx from daily bars). Analysis uses post-close data style.")

    # Try to get a proxy for KSE100 via yahoo if available, else sample heavy weight
    kse_df = get_stock_history("OGDC", start="2023-01-01")  # fallback liquid name; real KSE via yahoo sometimes ^KSE
    # Better attempt for index
    import yfinance as yf
    try:
        kse_y = yf.Ticker("^KSE").history(period="2y")
        if kse_y is not None and not kse_y.empty:
            kse_y = kse_y.reset_index()
            kse_y["Date"] = pd.to_datetime(kse_y["Date"]).dt.tz_localize(None)
            kse_df = kse_y
    except Exception:
        pass

    if kse_df is None or kse_df.empty:
        st.warning("Could not load KSE-100 history right now. Try refresh later.")
    else:
        ana = full_analysis(kse_df, "KSE-100")
        mtf = multi_timeframe_summary(kse_df)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Last", f"{ana.get('last_close', '—')}")
        m2.metric("Trend (Daily)", ana.get("trend", "—"))
        m3.metric("RSI(14)", ana.get("rsi", "—"))
        m4.metric("ATR", ana.get("atr", "—"))

        st.markdown("#### Multi-timeframe trend")
        t1, t2, t3 = st.columns(3)
        t1.info(f"**Daily:** {mtf.get('Daily')}")
        t2.info(f"**Weekly:** {mtf.get('Weekly')}")
        t3.info(f"**Monthly:** {mtf.get('Monthly')}")

        st.markdown("#### Expected Support & Resistance")
        s_col, r_col = st.columns(2)
        with s_col:
            st.success("Support levels")
            for s in ana.get("support") or ["—"]:
                st.write(f"• {s}")
        with r_col:
            st.error("Resistance levels")
            for r in ana.get("resistance") or ["—"]:
                st.write(f"• {r}")

        ell = ana.get("elliott") or {}
        st.markdown(f"**Swing structure (Elliott-style):** {ell.get('bias', '—')}  \n_{ell.get('note', '')}_")

        # Chart
        d = add_indicators(kse_df)
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.7, 0.3], vertical_spacing=0.03)
        fig.add_trace(go.Candlestick(
            x=d["Date"], open=d["Open"], high=d["High"], low=d["Low"], close=d["Close"], name="KSE"
        ), row=1, col=1)
        if "SMA20" in d.columns:
            fig.add_trace(go.Scatter(x=d["Date"], y=d["SMA20"], name="SMA20", line=dict(width=1)), row=1, col=1)
        if "SMA50" in d.columns:
            fig.add_trace(go.Scatter(x=d["Date"], y=d["SMA50"], name="SMA50", line=dict(width=1)), row=1, col=1)
        if "RSI" in d.columns:
            fig.add_trace(go.Scatter(x=d["Date"], y=d["RSI"], name="RSI", line=dict(width=1, color="purple")), row=2, col=1)
            fig.add_hline(y=70, line_dash="dot", row=2, col=1)
            fig.add_hline(y=30, line_dash="dot", row=2, col=1)
        fig.update_layout(height=520, xaxis_rangeslider_visible=False, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(fig, use_container_width=True)

# ===== 5. Hot Sectors =====
with tab_sectors:
    st.subheader("Most probable / hottest sectors today")
    st.caption("Ranked for scalping · intraday · swing bias. Based on free sector snapshot + common PSX drivers.")
    sec_df = rank_sectors()
    if sec_df is not None and not sec_df.empty:
        st.dataframe(
            sec_df.rename(columns={"sector": "Sector", "score": "Heat Score", "reason": "Why"}),
            use_container_width=True,
            hide_index=True,
        )
        st.bar_chart(sec_df.set_index("sector")["score"])
    else:
        st.info("Sector data temporarily unavailable.")

# ===== 6. Stock Ideas =====
with tab_stocks:
    st.subheader("High-probability stock ideas")
    st.caption(
        "After market-close style analysis: fundamental context (sector) + technical + Elliott-style structure. "
        "Entry / exit plans for scalping, intraday and swing. **Not advice – do your own research.**"
    )
    if st.button("Generate / refresh shortlist", type="primary"):
        st.cache_data.clear()
    with st.spinner("Running analysis on liquid KSE-100 names (free data)…"):
        shortlist = generate_stock_shortlist(max_stocks=10)

    if not shortlist:
        st.warning("Could not build shortlist (data source busy or offline). Try again in a few minutes.")
    else:
        for item in shortlist:
            with st.expander(f"**{item['symbol']}** · {item.get('sector', '')} · Score {item['score']} · {item['trend']}"):
                c1, c2, c3 = st.columns(3)
                c1.metric("Last", item.get("last_close"))
                c2.metric("RSI", item.get("rsi"))
                c3.write(f"MTF: D={item['mtf'].get('Daily')} | W={item['mtf'].get('Weekly')} | M={item['mtf'].get('Monthly')}")
                st.write(f"Support: {item.get('support')}  |  Resistance: {item.get('resistance')}")
                st.write(f"Elliott-style: {item.get('elliott', {}).get('bias')} — {item.get('elliott', {}).get('note')}")
                st.markdown("**Trade plans**")
                pcols = st.columns(3)
                for i, style in enumerate(["scalping", "intraday", "swing"]):
                    p = item["plans"][style]
                    with pcols[i]:
                        st.markdown(f"**{style.title()}**")
                        st.write(f"Side: {p['side']}")
                        st.write(f"Entry ≈ {p['entry']}")
                        st.write(f"Stop ≈ {p['stop']}")
                        st.write(f"Target ≈ {p['target']}")
                        st.caption(p["note"])

# ===== 7. About / How to run =====
with tab_about:
    st.subheader("How to run this bot for free forever")
    st.markdown("""
### What you get
- Oil (Brent + others) + USA & Asia index trends  
- **Important News** tab (whole-day impact filter)  
- **Breaking News** tab (only while PSX is open, high-impact)  
- KSE-100 support/resistance + multi-timeframe trend + swing structure  
- Hottest sectors ranking  
- Stock shortlist with scalping / intraday / swing entry-exit plans  

All data sources are free (yfinance, psxdata, public RSS). No Telegram, no paid host required.

### Easiest way (no PC needed)
1. Download the project ZIP.  
2. Create a free GitHub account and upload the folder as a new repository.  
3. Go to [share.streamlit.io](https://share.streamlit.io) → sign in with GitHub → **New app**.  
4. Select your repo, main file `app.py`, deploy.  
5. You get a permanent free public URL (app sleeps after long idle; any visit wakes it).  

This is free forever for public apps and needs **no credit card**.

### If you later have any computer / Android (Termux)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Open the local URL shown in the terminal.

### Gmail alerts
Use an App Password (not your normal Gmail password). Alerts can be triggered from the Breaking News tab.

### WhatsApp
True free automated WhatsApp push is not reliably available without paid Business API.  
Use the **Copy for WhatsApp** box on the Breaking News tab and paste into WhatsApp manually, or forward the email.

### Important notes
- Analysis is heuristic (technical + keyword news). **Not financial advice.**  
- Nightly full analysis style is simulated when you open the Index / Stocks tabs after close.  
- Continuous 24/7 monitoring without any device is not possible on pure free tiers; Streamlit Cloud + auto-refresh on visit is the practical free solution.  
- Keep the app public on Streamlit Cloud to stay on the free tier.
""")

st.markdown("---")
st.caption(f"PSX Advisor · Free edition · {now_pk.strftime('%Y-%m-%d %H:%M PKT')} · Data delayed · Not investment advice")
