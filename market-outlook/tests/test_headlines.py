import time
from datetime import datetime, timezone

import requests

import outlook
from fakes import FakeResponse, FakeSession

SINCE = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


def rss(*items):
    body = "".join(
        f"<item><title>{title}</title><link>https://news.example/{index}</link>{pub_date(date)}</item>"
        for index, (title, date) in enumerate(items)
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{body}</channel></rss>'.encode()


def pub_date(date):
    return f"<pubDate>{date}</pubDate>" if date else ""


def headline(title, hour=None, source="Feed"):
    published = datetime(2026, 12, 7, hour, tzinfo=timezone.utc) if hour is not None else None
    return outlook.Headline(title, source, published, "")


def test_fetch_feed_parses_titles_dates_and_links():
    session = FakeSession({"u": FakeResponse(content=rss(("Stocks rally", "Mon, 07 Dec 2026 12:30:00 GMT")))})

    [item] = outlook.fetch_feed(session, "MarketWatch", "u")

    assert item == outlook.Headline(
        "Stocks rally", "MarketWatch", datetime(2026, 12, 7, 12, 30, tzinfo=timezone.utc), "https://news.example/0"
    )


def test_fetch_feed_sends_user_agent_and_timeout():
    session = FakeSession({"u": FakeResponse(content=rss(("A", None)))})

    outlook.fetch_feed(session, "Feed", "u")

    assert session.gets[0][1]["headers"]["User-Agent"] == outlook.config.RSS_USER_AGENT
    assert session.gets[0][1]["timeout"] == outlook.config.HTTP_TIMEOUT_SECONDS


def test_fetch_feed_cleans_whitespace_entities_and_skips_blank_titles():
    session = FakeSession({"u": FakeResponse(content=rss(("  S&amp;P 500\n  hits   record ", None), ("   ", None)))})

    titles = [item.title for item in outlook.fetch_feed(session, "Feed", "u")]

    assert titles == ["S&P 500 hits record"]


def test_fetch_feed_rejects_empty_feed():
    session = FakeSession({"u": FakeResponse(content=b"<html>blocked</html>")})

    try:
        outlook.fetch_feed(session, "Feed", "u")
    except ValueError as error:
        assert "Feed returned no entries" in str(error)
    else:
        raise AssertionError("empty feed was accepted")


def test_entry_time_falls_back_to_updated():
    parsed = time.strptime("2026-12-07 09:15:00", "%Y-%m-%d %H:%M:%S")

    assert outlook.entry_time({"updated_parsed": parsed}) == datetime(2026, 12, 7, 9, 15, tzinfo=timezone.utc)
    assert outlook.entry_time({}) is None


def test_newest_unique_sorts_dedupes_and_limits():
    items = [headline("Old", 1), headline("New", 9), headline("NEW", 5, "Other"), headline("Oldest", 0), headline("Mid", 4)]

    result = outlook.newest_unique(items, 3)

    assert [(item.title, item.source) for item in result] == [("New", "Feed"), ("Mid", "Feed"), ("Old", "Feed")]


def test_only_overnight_dated_headlines_are_kept():
    session = FakeSession({"u": FakeResponse(content=rss(
        ("Fresh", "Mon, 07 Dec 2026 09:00:00 GMT"),
        ("Edge", "Mon, 07 Dec 2026 06:00:00 GMT"),
        ("Stale", "Mon, 07 Dec 2026 05:59:59 GMT"),
        ("Undated", None),
    ))})

    result, failed = outlook.fetch_headlines(session, {"Feed": "u"}, SINCE, 10)

    assert [item.title for item in result] == ["Fresh", "Edge"]
    assert failed == []


def test_one_failed_feed_does_not_stop_the_rest(caplog):
    session = FakeSession({
        "good": FakeResponse(content=rss(("Fed holds rates", "Mon, 07 Dec 2026 11:00:00 GMT"))),
        "down": requests.Timeout("slow"),
        "gone": FakeResponse(404),
    })

    result, failed = outlook.fetch_headlines(session, {"Good": "good", "Down": "down", "Gone": "gone"}, SINCE, 10)

    assert [item.title for item in result] == ["Fed holds rates"]
    assert failed == ["Down", "Gone"]
    assert "RSS feed Down failed" in caplog.text
    assert "RSS feed Gone failed" in caplog.text


def test_every_feed_failing_returns_no_headlines_and_names_every_feed():
    assert outlook.fetch_headlines(FakeSession(), {"A": "a", "B": "b"}, SINCE, 10) == ([], ["A", "B"])


def test_feeds_read_but_nothing_new_returns_no_headlines_and_no_failures():
    session = FakeSession({"u": FakeResponse(content=rss(("Stale", "Mon, 07 Dec 2026 05:00:00 GMT")))})

    assert outlook.fetch_headlines(session, {"Feed": "u"}, SINCE, 10) == ([], [])
