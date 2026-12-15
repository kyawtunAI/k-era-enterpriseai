"""POST /auth/invite sends mail only through send_email.

These tests prove a test-domain invite, and an invite with delivery disabled,
never construct an SMTP connection, and that a normal address still does.
"""
import logging

import pytest

from backend.config import Settings, settings
from backend.email_util import send_email

_SUBJECT = "Invitation to join Role Test"
_HTML = "<p>invite body</p>"


@pytest.mark.parametrize(
    "address",
    [
        "hr@example.com",
        "hr@example.net",
        "hr@example.org",
        "hr@mail.example.com",
        "HR@Example.COM",
        "hr@company.test",
        "hr@company.invalid",
        "hr@company.example",
        "hr@company.localhost",
        "hr@test",
        "hr@invalid",
        "hr@example",
        "Invitee <hr@example.com>",
    ],
)
def test_reserved_test_domain_never_opens_smtp(smtp_guard, monkeypatch, caplog, address):
    monkeypatch.setattr(settings, "email_enabled", "true")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    with caplog.at_level(logging.WARNING, logger="backend.email_util"):
        assert send_email(address, _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()
    assert "reserved test domain" in caplog.text
    assert "test-only-password" not in caplog.text
    assert _HTML not in caplog.text


@pytest.mark.parametrize("flag", ["false", "0", "no", "off", "FALSE"])
def test_email_disabled_never_opens_smtp(smtp_guard, monkeypatch, caplog, flag):
    monkeypatch.setattr(settings, "email_enabled", flag)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    with caplog.at_level(logging.WARNING, logger="backend.email_util"):
        assert send_email("person@company.com", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()
    assert "person@company.com" in caplog.text
    assert "test-only-password" not in caplog.text
    assert _HTML not in caplog.text


def test_role_test_address_is_not_sent_from_a_local_run(smtp_guard, caplog):
    """12 Dec 2026: a local role test invited hr_625d19@r.co and Gmail bounced it."""
    with caplog.at_level(logging.WARNING, logger="backend.email_util"):
        assert send_email("hr_625d19@r.co", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()
    assert "unset outside production" in caplog.text


@pytest.mark.parametrize("flag", ["true", "1", "yes", "on"])
def test_normal_address_goes_through_smtp_when_enabled(smtp_guard, monkeypatch, flag):
    monkeypatch.setattr(settings, "email_enabled", flag)
    assert send_email("person@company.com", _SUBJECT, _HTML) is True
    smtp_guard.assert_called_once_with("smtp.guard.test", 587, timeout=20)
    server = smtp_guard.return_value.__enter__.return_value
    server.starttls.assert_called_once_with()
    server.login.assert_called_once_with("sender@company.com", "test-only-password")
    server.send_message.assert_called_once()
    sent = server.send_message.call_args.args[0]
    assert sent["To"] == "person@company.com"
    assert sent["Subject"] == _SUBJECT


@pytest.mark.parametrize(
    "address",
    [
        "person@company.com",
        "person@test.com",       # .com name, not the reserved .test TLD
        "person@myexample.com",  # must not match the example.com block
        "hr_625d19@r.co",        # not reserved; production still delivers
    ],
)
def test_production_still_sends_to_real_addresses(smtp_guard, monkeypatch, address):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    assert send_email(address, _SUBJECT, _HTML) is True
    smtp_guard.assert_called_once()


def test_environment_production_sends_without_railway(smtp_guard, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert send_email("person@company.com", _SUBJECT, _HTML) is True
    smtp_guard.assert_called_once()


@pytest.mark.parametrize(
    "marker",
    ["RAILWAY_ENVIRONMENT_NAME", "RAILWAY_ENVIRONMENT_ID", "RAILWAY_PROJECT_ID"],
)
def test_railway_runtime_still_sends_when_flag_is_unset(smtp_guard, monkeypatch, marker):
    monkeypatch.setenv(marker, "production")
    assert send_email("person@company.com", _SUBJECT, _HTML) is True
    smtp_guard.assert_called_once()


def test_explicit_disable_wins_on_railway(smtp_guard, monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    monkeypatch.setattr(settings, "email_enabled", "false")
    assert send_email("person@company.com", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()


def test_unrecognized_flag_does_not_open_smtp(smtp_guard, monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", "yesplease")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    assert send_email("person@company.com", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()


def test_missing_smtp_credentials_do_not_open_a_connection(smtp_guard, monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", "true")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    assert send_email("person@company.com", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()


def test_invalid_recipient_does_not_open_smtp(smtp_guard, monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", "true")
    assert send_email("not-an-email", _SUBJECT, _HTML) is False
    smtp_guard.assert_not_called()


def test_settings_reads_email_enabled_as_text(monkeypatch):
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    fresh = Settings()
    assert fresh.email_enabled == "false"
