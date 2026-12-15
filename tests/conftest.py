"""Keep the suite from ever opening a real SMTP connection.

SMTP credentials in the environment or a local .env must not leak into a test.
The host is a reserved name, and smtplib is replaced before any test runs.
"""
from unittest.mock import MagicMock

import pytest

from backend.config import settings


@pytest.fixture(autouse=True)
def smtp_guard(monkeypatch):
    for name in (
        "RAILWAY_ENVIRONMENT",
        "RAILWAY_ENVIRONMENT_NAME",
        "RAILWAY_ENVIRONMENT_ID",
        "RAILWAY_PROJECT_ID",
        "ENVIRONMENT",
        "APP_ENV",
        "EMAIL_ENABLED",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setattr(settings, "email_enabled", "")
    monkeypatch.setattr(settings, "smtp_host", "smtp.guard.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "sender@company.com")
    monkeypatch.setattr(settings, "smtp_password", "test-only-password")
    monkeypatch.setattr(settings, "smtp_from", "sender@company.com")

    server = MagicMock(name="smtp-server")
    server.__enter__.return_value = server
    smtp = MagicMock(name="SMTP", return_value=server)
    monkeypatch.setattr("backend.email_util.smtplib.SMTP", smtp)
    monkeypatch.setattr("backend.email_util.smtplib.SMTP_SSL", MagicMock(name="SMTP_SSL"))
    return smtp
