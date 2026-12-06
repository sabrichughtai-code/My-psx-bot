# PSX Advisor Bot (Free Forever)

Complete Pakistan Stock Exchange advisor dashboard.

## Features

1. **Oil & Global** – Brent / WTI + US indexes (S&P, Dow, Nasdaq) + Asia (Nikkei, Hang Seng, Shanghai, Sensex) with trend.
2. **Important News** – National + international news filtered by keywords that can move PSX / sectors / stocks.
3. **Breaking News** – High-impact items during PSX trading hours (09:30–15:30 PKT). Copyable message for WhatsApp + optional Gmail alert.
4. **Index Analysis** – KSE-100 support & resistance, multi-timeframe trend (Daily / Weekly / Monthly), RSI, Elliott-style swing structure, chart.
5. **Hot Sectors** – Ranked sectors suitable for scalping / intraday / swing.
6. **Stock Ideas** – Shortlist of liquid names with symbol, sector, technical + Elliott-style view, and concrete entry / stop / target plans for scalping, intraday and swing.

## Zero cost stack

- Data: `yfinance` + `psxdata` (free, no key)
- News: public RSS (Dawn, Business Recorder, etc.)
- UI: Streamlit
- Hosting option: **Streamlit Community Cloud** (free forever for public apps, no credit card)

No Telegram, no Render/Heroku paid tiers required.

## Quick start – no PC required

1. Download / unzip this project.
2. Create free GitHub account → New repository → Upload all files.
3. Visit https://share.streamlit.io → Sign in with GitHub → **Create app**.
4. Choose your repo, branch `main`, file `app.py` → Deploy.
5. Open the `*.streamlit.app` URL on any phone or computer.

That is the end product. It stays free.

## Local run (if you have any computer or Termux)

```bash
cd psx_advisor
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Gmail alerts

1. Google Account → Security → 2-Step Verification → App passwords.
2. Generate password for “Mail”.
3. Paste Gmail + App Password in the sidebar of the app.
4. Use the “Email me these breaking items” button on the Breaking News tab.

## Disclaimer

This tool is for educational and informational purposes only. It is **not** investment advice. Stock trading involves risk of loss. Always verify data and do your own research before any trade.
