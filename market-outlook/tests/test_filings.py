from datetime import datetime, timezone

import pytest
import requests

import outlook
from fakes import FakeResponse, FakeSession

SINCE = datetime(2026, 12, 3, 8, 30, tzinfo=outlook.EASTERN)
APPLE = outlook.Company("AAPL", "0000320193", "Apple Inc.")
TICKERS_JSON = {
    "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    "1": {"cik_str": 789019, "ticker": "MSFT", "title": "MICROSOFT CORP"},
    "2": {"cik_str": 884394, "ticker": "SPY", "title": "SPDR S&P 500 ETF TRUST"},
}


def submissions(*rows):
    columns = {column: [row[index] for row in rows] for index, column in enumerate(outlook.SEC_COLUMNS)}
    columns["primaryDocDescription"] = ["ignored"] * len(rows)
    return {"filings": {"recent": columns}}


def row(form, accepted, accession="0001140361-26-046868", document="doc.htm", items=""):
    return (form, accepted, accession, document, items)


def submissions_url(cik):
    return outlook.SEC_SUBMISSIONS_URL.format(cik=cik)


def test_load_companies_pads_cik_to_ten_digits():
    session = FakeSession({outlook.SEC_TICKERS_URL: FakeResponse(payload=TICKERS_JSON)})

    companies = outlook.load_companies(session)

    assert companies["AAPL"] == APPLE
    assert companies["SPY"].cik == "0000884394"


def test_lookup_company_is_case_insensitive():
    assert outlook.lookup_company({"AAPL": APPLE}, "aapl") == APPLE


def test_lookup_company_rejects_unknown_ticker():
    with pytest.raises(KeyError):
        outlook.lookup_company({"AAPL": APPLE}, "ZZZZ")


def test_sec_session_sends_user_agent():
    assert outlook.sec_session("Jane Doe jane@example.com").headers["User-Agent"] == "Jane Doe jane@example.com"


def test_every_sec_request_waits_first(no_sleep):
    session = FakeSession({outlook.SEC_TICKERS_URL: FakeResponse(payload={})})

    outlook.sec_get_json(session, outlook.SEC_TICKERS_URL)
    outlook.sec_get_json(session, outlook.SEC_TICKERS_URL)

    assert no_sleep == [0.15, 0.15]
    assert 1 / outlook.config.SEC_REQUEST_DELAY_SECONDS < 10


def test_sec_error_status_raises():
    session = FakeSession({outlook.SEC_TICKERS_URL: FakeResponse(403)})

    with pytest.raises(requests.HTTPError):
        outlook.sec_get_json(session, outlook.SEC_TICKERS_URL)


def test_sec_acceptance_time_is_parsed_as_utc():
    recent = submissions(row("4", "2026-12-03T23:35:15.000Z"))["filings"]["recent"]

    [filing] = outlook.recent_filings(APPLE, recent, SINCE)

    assert filing.accepted == datetime(2026, 12, 3, 23, 35, 15, tzinfo=timezone.utc)


def test_recent_filings_keeps_tracked_forms_inside_window():
    recent = submissions(
        row("8-K", "2026-12-04T21:05:00.000Z", items="2.02,9.01"),
        row("4", "2026-12-03T23:35:15.000Z"),
        row("144", "2026-12-04T12:00:00.000Z"),
        row("8-K/A", "2026-12-04T12:00:00.000Z"),
        row("10-Q", "2026-12-03T13:29:59.000Z"),
    )["filings"]["recent"]

    filings = outlook.recent_filings(APPLE, recent, SINCE)

    assert [filing.form for filing in filings] == ["8-K", "4"]


def test_window_start_is_inclusive():
    recent = submissions(row("10-K", "2026-12-03T13:30:00.000Z"))["filings"]["recent"]

    assert len(outlook.recent_filings(APPLE, recent, SINCE)) == 1


def test_filing_fields_and_archive_url():
    recent = submissions(
        row("8-K", "2026-12-04T21:05:00.000Z", "0000320193-26-000101", "aapl-20261204.htm", "2.02,9.01")
    )["filings"]["recent"]

    filing = outlook.recent_filings(APPLE, recent, SINCE)[0]

    assert filing.ticker == "AAPL"
    assert filing.company == "Apple Inc."
    assert filing.description == "Results of Operations and Financial Condition; Financial Statements and Exhibits"
    assert filing.url == "https://www.sec.gov/Archives/edgar/data/320193/000032019326000101/aapl-20261204.htm"


@pytest.mark.parametrize(
    ("form", "items", "expected"),
    [
        ("8-K", "5.02", "Departure or Appointment of Directors or Officers"),
        ("8-K", "6.05", "Item 6.05"),
        ("8-K", "", "Current report"),
        ("8-K", " 7.01 , ", "Regulation FD Disclosure"),
        ("10-Q", "", "Quarterly report"),
        ("10-K", "", "Annual report"),
        ("4", "", "Insider transaction report"),
    ],
)
def test_filing_description(form, items, expected):
    assert outlook.filing_description(form, items) == expected


def test_filing_text_reads_as_a_sentence():
    filing = outlook.Filing("AAPL", "Apple Inc.", "4", SINCE, "Insider transaction report", "u")

    assert outlook.filing_text(filing) == "Apple Inc. filed Form 4: Insider transaction report"


def test_fetch_filings_merges_tickers_newest_first():
    session = FakeSession({
        outlook.SEC_TICKERS_URL: FakeResponse(payload=TICKERS_JSON),
        submissions_url("0000320193"): FakeResponse(payload=submissions(row("4", "2026-12-04T10:00:00.000Z"))),
        submissions_url("0000789019"): FakeResponse(payload=submissions(row("10-Q", "2026-12-04T20:00:00.000Z"))),
    })

    filings, failed = outlook.fetch_filings(session, ["AAPL", "MSFT"], SINCE)

    assert [filing.ticker for filing in filings] == ["MSFT", "AAPL"]
    assert failed == []


def test_one_failed_ticker_does_not_stop_the_rest(caplog):
    session = FakeSession({
        outlook.SEC_TICKERS_URL: FakeResponse(payload=TICKERS_JSON),
        submissions_url("0000320193"): requests.ConnectionError("reset"),
        submissions_url("0000789019"): FakeResponse(payload=submissions(row("10-Q", "2026-12-04T20:00:00.000Z"))),
    })

    filings, failed = outlook.fetch_filings(session, ["AAPL", "ZZZZ", "MSFT"], SINCE)

    assert [filing.ticker for filing in filings] == ["MSFT"]
    assert failed == ["AAPL", "ZZZZ"]
    assert "SEC filings for AAPL failed" in caplog.text
    assert "SEC filings for ZZZZ failed" in caplog.text


def test_failed_ticker_map_marks_every_ticker_failed(caplog):
    session = FakeSession({outlook.SEC_TICKERS_URL: FakeResponse(503)})

    filings, failed = outlook.fetch_filings(session, ["AAPL", "MSFT"], SINCE)

    assert filings == []
    assert failed == ["AAPL", "MSFT"]
    assert "SEC ticker map failed" in caplog.text


def test_malformed_submissions_counts_as_failed_ticker():
    session = FakeSession({
        outlook.SEC_TICKERS_URL: FakeResponse(payload=TICKERS_JSON),
        submissions_url("0000320193"): FakeResponse(payload={"filings": {}}),
    })

    assert outlook.fetch_filings(session, ["AAPL"], SINCE) == ([], ["AAPL"])


def test_fetch_filings_uses_padded_cik_url():
    session = FakeSession({
        outlook.SEC_TICKERS_URL: FakeResponse(payload=TICKERS_JSON),
        submissions_url("0000884394"): FakeResponse(payload=submissions()),
    })

    outlook.fetch_filings(session, ["SPY"], SINCE)

    assert session.gets[-1][0] == "https://data.sec.gov/submissions/CIK0000884394.json"
