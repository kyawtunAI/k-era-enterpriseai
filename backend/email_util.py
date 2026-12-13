"""Send emails via SMTP (e.g. Gmail).

If SMTP isn't configured in .env, `send_email` returns False and the app falls back to
just showing the invite link (so nothing breaks without email set up).
"""
import smtplib
from email.message import EmailMessage

from backend.config import settings


def email_configured() -> bool:
    return bool(settings.smtp_user and settings.smtp_password)


def send_email(to: str, subject: str, html: str, text: str | None = None) -> bool:
    """Send an HTML email. Returns True if sent, False if not configured / failed."""
    if not email_configured():
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = to
    msg.set_content(text or "Please view this message in an HTML-capable email client.")
    msg.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False
