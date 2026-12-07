from datetime import date, datetime, timezone

import pytest

import outlook

NOW = datetime(2026, 12, 7, 8, 30, tzinfo=outlook.EASTERN)
SINCE = datetime(2026, 12, 4, 8, 30, tzinfo=outlook.EASTERN)
POSITIVE = outlook.Sentiment("positive", 0.934)
NEGATIVE = outlook.Sentiment("negative", 0.81)
FILING = outlook.Filing(
    "AAPL", "Apple Inc.", "4", datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc), "Insider transaction report", "https://sec.example/f"
)
HEADLINE = outlook.Headline("Stocks slide", "CNBC", None, "https://news.example/h")


@pytest.mark.parametrize(
    ("weekday", "expected_start"),
    [
        (datetime(2026, 12, 7, 8, 30), datetime(2026, 12, 4, 8, 30)),
        (datetime(2026, 12, 8, 8, 30), datetime(2026, 12, 7, 8, 30)),
        (datetime(2026, 12, 11, 8, 30), datetime(2026, 12, 10, 8, 30)),
        (datetime(2026, 12, 12, 10, 0), datetime(2026, 12, 11, 10, 0)),
        (datetime(2026, 12, 13, 10, 0), datetime(2026, 12, 11, 10, 0)),
    ],
)
def test_lookback_covers_previous_weekday(weekday, expected_start):
    now = weekday.replace(tzinfo=outlook.EASTERN)

    assert outlook.lookback_start(now) == expected_start.replace(tzinfo=outlook.EASTERN)


def test_monday_lookback_across_dst_change_keeps_wall_clock_time():
    monday_after_dst_ends = datetime(2026, 11, 2, 8, 30, tzinfo=outlook.EASTERN)

    start = outlook.lookback_start(monday_after_dst_ends)

    assert (start.hour, start.minute, start.day) == (8, 30, 30)


def test_macro_line():
    delta = outlook.MacroDelta("DGS10", "10Y Treasury", date(2026, 12, 4), 4.2512, 0.031)

    assert outlook.macro_line(delta) == "• 10Y Treasury (`DGS10`): 4.25 (+0.03) as of Dec 04"


def test_macro_line_never_shows_negative_zero():
    delta = outlook.MacroDelta("VIXCLS", "VIX", date(2026, 12, 4), 15.0, -0.001)

    assert "(+0.00)" in outlook.macro_line(delta)


def test_empty_macro_section_says_unavailable():
    assert outlook.macro_section([]) == ["**Macro**", "_Unavailable, see outlook.log_"]


def test_filing_line_with_sentiment():
    line = outlook.filing_line(FILING, POSITIVE)

    assert line == "🟢 **AAPL** Form 4 · Insider transaction report (positive 0.93) [link](<https://sec.example/f>)"


def test_unscored_lines_have_no_sentiment_suffix():
    line = outlook.headline_line(HEADLINE, None)

    assert line == "▫️ Stocks slide · _CNBC_ [link](<https://news.example/h>)"


def test_headline_without_link_omits_link():
    line = outlook.headline_line(outlook.Headline("Quiet open", "Yahoo Finance", None, ""), NEGATIVE)

    assert line == "🔴 Quiet open · _Yahoo Finance_ (negative 0.81)"


def test_filings_section_with_no_filings():
    assert outlook.filings_section([], [], SINCE) == ["**SEC filings since Fri 08:30 ET**", "_No new filings._"]


def test_filings_section_reports_failed_tickers():
    lines = outlook.filings_section([(FILING, None)], ["NVDA", "TSLA"], SINCE)

    assert lines[-1] == "_Could not check NVDA, TSLA, see outlook.log_"
    assert len(lines) == 3


def test_headlines_section_with_nothing_new_says_so():
    assert outlook.headlines_section([], []) == ["**Headlines**", "_No new headlines._"]


def test_headlines_section_reports_failed_feeds():
    lines = outlook.headlines_section([(HEADLINE, None)], ["CNBC", "MarketWatch"])

    assert lines[-1] == "_Could not read CNBC, MarketWatch, see outlook.log_"
    assert len(lines) == 3


def test_headlines_section_with_every_feed_failed():
    assert outlook.headlines_section([], ["CNBC"]) == ["**Headlines**", "_Could not read CNBC, see outlook.log_"]


def test_full_briefing_layout():
    macro = [outlook.MacroDelta("VIXCLS", "VIX", date(2026, 12, 4), 17.5, 2.5)]

    briefing = outlook.format_briefing(NOW, SINCE, macro, [(FILING, POSITIVE)], [], [(HEADLINE, NEGATIVE)], [])

    assert briefing.split("\n") == [
        "**📈 Market Outlook · Mon Dec 07, 2026**",
        "",
        "**Macro**",
        "• VIX (`VIXCLS`): 17.50 (+2.50) as of Dec 04",
        "",
        "**SEC filings since Fri 08:30 ET**",
        "🟢 **AAPL** Form 4 · Insider transaction report (positive 0.93) [link](<https://sec.example/f>)",
        "",
        "**Headlines**",
        "🔴 Stocks slide · _CNBC_ (negative 0.81) [link](<https://news.example/h>)",
    ]


def test_headline_markdown_is_escaped():
    line = outlook.headline_line(outlook.Headline("Fed *cuts* rates_now || [AI]", "CNBC", None, ""), None)

    assert line == r"▫️ Fed \*cuts\* rates\_now \|\| \[AI\] · _CNBC_"


def test_escape_markdown_escapes_backslash_and_backtick():
    assert outlook.escape_markdown(r"a\b `c` ~d~ >e") == r"a\\b \`c\` \~d\~ \>e"
