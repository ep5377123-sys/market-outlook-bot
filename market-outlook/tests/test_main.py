from datetime import datetime

import pytest
import requests

import outlook


@pytest.fixture
def settings(monkeypatch, tmp_path):
    monkeypatch.setattr(outlook.config, "LOG_FILE", tmp_path / "outlook.log")
    monkeypatch.setattr(outlook.config, "FRED_API_KEY", "fred-key")
    monkeypatch.setattr(outlook.config, "SEC_USER_AGENT", "Jane Doe jane@example.com")
    monkeypatch.setattr(outlook.config, "DISCORD_WEBHOOK_URL", "https://discord.example/api/webhooks/1/secret-token")
    return tmp_path / "outlook.log"


@pytest.fixture
def briefing(monkeypatch):
    monkeypatch.setattr(outlook, "build_briefing", lambda now: "**Briefing**\nall good")


@pytest.fixture
def sent(monkeypatch):
    posts = []
    monkeypatch.setattr(outlook, "post_to_discord", lambda session, url, chunks: posts.append((url, chunks)))
    return posts


def test_missing_settings_lists_every_empty_secret(monkeypatch):
    monkeypatch.setattr(outlook.config, "FRED_API_KEY", "")
    monkeypatch.setattr(outlook.config, "SEC_USER_AGENT", "")
    monkeypatch.setattr(outlook.config, "DISCORD_WEBHOOK_URL", "")

    assert outlook.missing_settings(dry_run=False) == ["FRED_API_KEY", "SEC_USER_AGENT", "DISCORD_WEBHOOK_URL"]
    assert outlook.missing_settings(dry_run=True) == ["FRED_API_KEY", "SEC_USER_AGENT"]


def test_run_stops_when_settings_missing(settings, monkeypatch, sent):
    monkeypatch.setattr(outlook.config, "DISCORD_WEBHOOK_URL", "")

    assert outlook.main([]) == 1
    assert sent == []
    assert "Missing settings in .env: DISCORD_WEBHOOK_URL" in settings.read_text(encoding="utf-8")


def test_run_posts_briefing(settings, briefing, sent):
    assert outlook.main([]) == 0
    assert sent == [("https://discord.example/api/webhooks/1/secret-token", ["**Briefing**\nall good"])]
    assert "Sent 1 Discord message(s)" in settings.read_text(encoding="utf-8")


def test_dry_run_prints_and_does_not_post(settings, briefing, sent, capsys):
    assert outlook.main(["--dry-run"]) == 0
    assert sent == []
    assert "all good" in capsys.readouterr().out


def test_delivery_failure_exits_nonzero_without_logging_webhook(settings, briefing, monkeypatch):
    def reject(session, url, chunks):
        raise requests.ConnectionError(f"cannot reach {url}")

    monkeypatch.setattr(outlook, "post_to_discord", reject)

    assert outlook.main([]) == 1
    log_text = settings.read_text(encoding="utf-8")
    assert "Discord delivery failed (ConnectionError)" in log_text
    assert "secret-token" not in log_text


def test_unexpected_error_is_logged_and_exits_nonzero(settings, monkeypatch):
    def explode(now):
        raise RuntimeError("bug")

    monkeypatch.setattr(outlook, "build_briefing", explode)

    assert outlook.main([]) == 1
    assert "Run aborted" in settings.read_text(encoding="utf-8")


def test_build_briefing_wires_every_source(settings, monkeypatch):
    seen = {}
    monkeypatch.setattr(outlook, "fetch_macro", lambda fred, series, start: seen.setdefault("macro_start", start) and [])
    monkeypatch.setattr(outlook, "fetch_filings", lambda session, watchlist, since: seen.setdefault("since", since) and ([], ["NVDA"]))
    monkeypatch.setattr(outlook, "fetch_headlines", lambda session, feeds, since, limit: seen.setdefault("limit", limit) and ([], ["CNBC"]))
    monkeypatch.setattr(outlook, "load_classifier", lambda: None)
    now = datetime(2026, 12, 7, 8, 30, tzinfo=outlook.EASTERN)

    text = outlook.build_briefing(now)

    assert seen["since"] == datetime(2026, 12, 4, 8, 30, tzinfo=outlook.EASTERN)
    assert str(seen["macro_start"]) == "2026-08-09"
    assert seen["limit"] == 10
    assert "_Could not check NVDA, see outlook.log_" in text
    assert "**Headlines**\n_Could not read CNBC, see outlook.log_" in text
    assert "**Macro**\n_Unavailable, see outlook.log_" in text


def test_config_has_no_secret_values():
    source = (outlook.config.PROJECT_DIR / "config.py").read_text(encoding="utf-8")

    assert "discord.com/api/webhooks" not in source
    assert "@" not in source
