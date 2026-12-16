"""Send emails via SMTP (e.g. Gmail).

`send_email` returns False, and the invite API falls back to showing the link, when:

- SMTP is not configured
- delivery is off (EMAIL_ENABLED=false, or unset outside a production deploy)
- the recipient is missing or on a reserved test domain

Local and test runs must not open a real SMTP connection. Production invites to
real addresses still send. Reserved domains are skipped even in production.
"""
import json
import logging
import os
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage

from backend.config import settings

logger = logging.getLogger(__name__)

# RFC 2606 / 6761 names. These are not routable inboxes.
_RESERVED_DOMAINS = frozenset({"example.com", "example.net", "example.org"})
_RESERVED_SUFFIXES = (".test", ".invalid", ".example", ".localhost")

_ON = frozenset({"1", "true", "yes", "on"})
_OFF = frozenset({"0", "false", "no", "off"})


def email_configured() -> bool:
    return bool(settings.smtp_user and settings.smtp_password)


def _domain_of(address: str) -> str:
    raw = (address or "").strip().lower()
    if "<" in raw and ">" in raw:
        raw = raw.split("<", 1)[1].split(">", 1)[0].strip()
    if "@" not in raw:
        return ""
    return raw.rsplit("@", 1)[1].strip().rstrip(".")


def is_reserved_test_address(address: str) -> bool:
    """True for example.com/.net/.org (and subdomains) and the .test, .invalid, .example, .localhost TLDs."""
    domain = _domain_of(address)
    if not domain:
        return False
    if domain in _RESERVED_DOMAINS or any(domain.endswith("." + item) for item in _RESERVED_DOMAINS):
        return True
    for suffix in _RESERVED_SUFFIXES:
        label = suffix[1:]
        if domain == label or domain.endswith(suffix):
            return True
    return False


# Railway injects these into every deployment. RAILWAY_ENVIRONMENT itself is
# not one of them; older notes sometimes use that name, so it is accepted too.
_RAILWAY_MARKERS = (
    "RAILWAY_ENVIRONMENT_NAME",
    "RAILWAY_ENVIRONMENT_ID",
    "RAILWAY_PROJECT_ID",
    "RAILWAY_ENVIRONMENT",
)


def _hosted_production() -> bool:
    """True on a hosted production deploy.

    A Railway service gets RAILWAY_ENVIRONMENT_NAME (and the project id) with
    no extra configuration, so an existing production deploy keeps sending
    when EMAIL_ENABLED is unset. Any other host can set ENVIRONMENT or
    APP_ENV to production / prod, or set EMAIL_ENABLED=true. A preview or
    staging deploy that copied the SMTP credentials sets EMAIL_ENABLED=false.
    """
    for name in _RAILWAY_MARKERS:
        if os.environ.get(name, "").strip():
            return True
    env = (os.environ.get("ENVIRONMENT") or os.environ.get("APP_ENV") or "").strip().lower()
    return env in {"production", "prod"}


def delivery_suppressed(to: str) -> str | None:
    """Why this recipient must not be mailed, or None when a real send is allowed.

    Reserved test domains are always suppressed, including in production.
    An explicit EMAIL_ENABLED value wins over the production auto-detect.
    """
    if not _domain_of(to):
        return "invalid recipient"
    if is_reserved_test_address(to):
        return "reserved test domain"

    raw = (settings.email_enabled or "").strip().lower()
    if raw in _OFF:
        return "EMAIL_ENABLED is false"
    if raw in _ON:
        return None
    if raw not in {"", "auto"}:
        return "EMAIL_ENABLED is not a recognized value"
    if _hosted_production():
        return None
    return "EMAIL_ENABLED is unset outside production"


def _send_via_resend_api(to: str, subject: str, html: str,
                         from_addr: str, reply_to: str | None, api_key: str) -> bool:
    """Send through Resend's HTTPS API (port 443) — avoids SMTP port blocking."""
    payload = {"from": from_addr, "to": [to], "subject": subject, "html": html}
    if reply_to:
        payload["reply_to"] = reply_to
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            # Resend's API is behind Cloudflare, which blocks the default
            # Python-urllib user-agent as a bot (403, error code 1010).
            "User-Agent": "K-Era-EnterpriseAI/1.0",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
        logger.info("Email sent to %s via Resend API", to)
        return True
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:300]
        logger.warning("Resend API send to %s failed: HTTP %s: %s", to, e.code, detail)
        return False
    except Exception as e:
        logger.warning("Resend API send to %s failed: %s: %s", to, e.__class__.__name__, e)
        return False


def send_email(to: str, subject: str, html: str, text: str | None = None,
               reply_to: str | None = None) -> bool:
    """Send an HTML email. Returns True if sent, False if skipped or if sending failed.

    Uses Resend's HTTPS API when SMTP_HOST points at Resend (avoids blocked SMTP
    ports); otherwise falls back to a normal SMTP connection. Does not send when
    delivery is suppressed. The log line records the recipient and reason only —
    never the message body, which for invites contains the accept link.

    `reply_to` lets replies go to a real person (e.g. the inviting admin) even
    though the message is sent from a no-reply/platform address.
    """
    if not email_configured():
        return False

    reason = delivery_suppressed(to)
    if reason:
        logger.warning("Skipped email to %s (%s)", to, reason)
        return False

    from_addr = settings.smtp_from or settings.smtp_user
    # Resend: use the HTTPS API with the API key (stored in SMTP_PASSWORD).
    if "resend.com" in (settings.smtp_host or "").lower():
        return _send_via_resend_api(to, subject, html, from_addr, reply_to, settings.smtp_password)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = to
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text or "Please view this message in an HTML-capable email client.")
    msg.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        logger.info("Email sent to %s via %s", to, settings.smtp_host)
        return True
    except Exception as e:
        # Log the real reason (SMTP auth, unverified domain, etc.) without the body.
        logger.warning("SMTP send to %s failed: %s: %s", to, e.__class__.__name__, e)
        return False
