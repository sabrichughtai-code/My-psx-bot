"""
Free news collection via RSS + simple keyword impact scoring for PSX.
No paid APIs.
"""
from __future__ import annotations
import datetime as dt
from typing import List, Dict, Any
import feedparser
import streamlit as st
from dateutil import parser as dateparser
import pytz

# Free RSS sources (Pakistan + global markets)
RSS_FEEDS = [
    ("Dawn Business", "https://www.dawn.com/feeds/business"),
    ("Dawn Pakistan", "https://www.dawn.com/feeds/pakistan"),
    ("Business Recorder", "https://www.brecorder.com/feeds/latest-news"),
    ("ProPakistani", "https://propakistani.pk/feed/"),
    ("The Financial Daily", "https://thefinancialdaily.com/feed/"),
    ("Reuters Business", "https://feeds.reuters.com/reuters/businessNews"),
    ("BBC Business", "http://feeds.bbci.co.uk/news/business/rss.xml"),
    ("CNBC Top News", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
]

# Keywords that often move PSX / sectors
HIGH_IMPACT_KEYWORDS = [
    "interest rate", "policy rate", "sbp", "state bank", "rupee", "pkr", "dollar",
    "imf", "foreign reserves", "current account", "fiscal", "budget", "tax",
    "oil", "brent", "crude", "gas", "lng", "circular debt",
    "cement", "fertilizer", "textile", "bank", "banking", "power", "energy",
    "ogdc", "ppl", "hubc", "engro", "luck", "ffc", "ubl", "hbl", "mebl",
    "kse", "psx", "stock market", "index", "rally", "crash", "plunge",
    "election", "political", "protest", "strike", "flood", "monsoon",
    "export", "import", "remittance", "fdi", "privatization",
]

BREAKING_KEYWORDS = [
    "breaking", "urgent", "just in", "alert", "crash", "plunge", "surge",
    "rate cut", "rate hike", "default", "bailout", "emergency", "devaluation",
]


@st.cache_data(ttl=180, show_spinner=False)
def fetch_all_news(max_items_per_feed: int = 12) -> List[Dict[str, Any]]:
    items = []
    seen = set()
    for source, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:max_items_per_feed]:
                title = (e.get("title") or "").strip()
                if not title or title.lower() in seen:
                    continue
                seen.add(title.lower())
                link = e.get("link") or ""
                summary = (e.get("summary") or e.get("description") or "")[:400]
                published = e.get("published") or e.get("updated") or ""
                try:
                    pub_dt = dateparser.parse(published)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=pytz.UTC)
                except Exception:
                    pub_dt = dt.datetime.now(pytz.UTC)
                items.append({
                    "source": source,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "published": pub_dt,
                    "published_str": pub_dt.astimezone(pytz.timezone("Asia/Karachi")).strftime("%Y-%m-%d %H:%M PKT"),
                })
        except Exception:
            continue
    # newest first
    items.sort(key=lambda x: x["published"], reverse=True)
    return items


def score_impact(title: str, summary: str) -> tuple[int, str]:
    text = (title + " " + summary).lower()
    score = 0
    matched = []
    for kw in HIGH_IMPACT_KEYWORDS:
        if kw in text:
            score += 2
            matched.append(kw)
    for kw in BREAKING_KEYWORDS:
        if kw in text:
            score += 3
            matched.append(kw)
    # boost pure Pakistan market news
    if any(w in text for w in ["psx", "kse", "karachi stock", "pakistan stock"]):
        score += 3
    level = "Low"
    if score >= 8:
        level = "High"
    elif score >= 4:
        level = "Medium"
    return score, level


def classify_news(items: List[Dict[str, Any]], market_open: bool) -> Dict[str, List[Dict]]:
    important = []
    breaking = []
    for it in items:
        score, level = score_impact(it["title"], it.get("summary", ""))
        it["impact_score"] = score
        it["impact_level"] = level
        if score >= 4:
            important.append(it)
        # Breaking only when market is open and high impact
        if market_open and score >= 7:
            breaking.append(it)
    return {"important": important[:40], "breaking": breaking[:15]}
