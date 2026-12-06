"""
Free email alerts via Gmail SMTP (app password).
WhatsApp: free reliable push is not possible without paid API or unofficial risk;
we provide a copyable message instead.
"""
from __future__ import annotations
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import streamlit as st


def send_gmail_alert(
    to_email: str,
    subject: str,
    body: str,
    gmail_user: str,
    gmail_app_password: str,
) -> tuple[bool, str]:
    if not (to_email and gmail_user and gmail_app_password):
        return False, "Missing email credentials"
    try:
        msg = MIMEMultipart()
        msg["From"] = gmail_user
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(gmail_user, gmail_app_password)
            server.send_message(msg)
        return True, "Email sent"
    except Exception as e:
        return False, str(e)


def format_breaking_message(items: list) -> str:
    if not items:
        return "No breaking items right now."
    lines = ["PSX ADVISOR – BREAKING NEWS", ""]
    for it in items[:8]:
        lines.append(f"• {it.get('title')}")
        lines.append(f"  Source: {it.get('source')} | {it.get('published_str')}")
        if it.get("link"):
            lines.append(f"  {it['link']}")
        lines.append("")
    lines.append("Not financial advice. Verify before trading.")
    return "\n".join(lines)
