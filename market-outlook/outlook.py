import argparse
import logging
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import feedparser
import requests

import config

log = logging.getLogger("outlook")

EASTERN = ZoneInfo(config.TIMEZONE)
SATURDAY = 5
DISCORD_MARKDOWN = re.compile(r"([\\*_~`|>\[\]])")

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"
SEC_COLUMNS = ("form", "acceptanceDateTime", "accessionNumber", "primaryDocument", "items")

FORM_DESCRIPTIONS = {
    "8-K": "Current report",
    "10-Q": "Quarterly report",
    "10-K": "Annual report",
    "4": "Insider transaction report",
}
EIGHT_K_ITEMS = {
    "1.01": "Entry into a Material Definitive Agreement",
    "1.02": "Termination of a Material Definitive Agreement",
    "1.03": "Bankruptcy or Receivership",
    "1.05": "Material Cybersecurity Incident",
    "2.01": "Completion of Acquisition or Disposition of Assets",
    "2.02": "Results of Operations and Financial Condition",
    "2.03": "Creation of a Direct Financial Obligation",
    "2.04": "Triggering Event Accelerating a Financial Obligation",
    "2.05": "Costs of Exit or Disposal Activities",
    "2.06": "Material Impairments",
    "3.01": "Notice of Delisting or Listing Rule Failure",
    "3.02": "Unregistered Sales of Equity Securities",
    "3.03": "Material Modification to Rights of Security Holders",
    "4.01": "Change in Certifying Accountant",
    "4.02": "Non-Reliance on Previously Issued Financial Statements",
    "5.01": "Change in Control of Registrant",
    "5.02": "Departure or Appointment of Directors or Officers",
    "5.03": "Amendments to Articles of Incorporation or Bylaws",
    "5.07": "Shareholder Vote Results",
    "7.01": "Regulation FD Disclosure",
    "8.01": "Other Events",
    "9.01": "Financial Statements and Exhibits",
}
SENTIMENT_ICONS = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}
UNSCORED_ICON = "▫️"
DISCORD_ATTEMPTS = 3


@dataclass(frozen=True)
class MacroDelta:
    series_id: str
    label: str
    observed: date
    value: float
    change: float


@dataclass(frozen=True)
class Company:
    ticker: str
    cik: str
    name: str


@dataclass(frozen=True)
class Filing:
    ticker: str
    company: str
    form: str
    accepted: datetime
    description: str
    url: str


@dataclass(frozen=True)
class Headline:
    title: str
    source: str
    published: datetime | None
    link: str


@dataclass(frozen=True)
class Sentiment:
    label: str
    score: float


def lookback_start(now):
    start = now - timedelta(days=1)
    while start.weekday() >= SATURDAY:
        start -= timedelta(days=1)
    return start


def fetch_macro(fred, series, start):
    deltas = []
    for series_id, label in series.items():
        try:
            values = fred.get_series(series_id, observation_start=start)
            deltas.append(macro_delta(series_id, label, values))
        except Exception:
            log.exception("FRED series %s failed", series_id)
    return deltas


def macro_delta(series_id, label, values):
    observed = values.dropna()
    if len(observed) < 2:
        raise ValueError(f"{series_id} has fewer than two observations")
    latest = float(observed.iloc[-1])
    previous = float(observed.iloc[-2])
    return MacroDelta(series_id, label, observed.index[-1].date(), latest, latest - previous)


def sec_session(user_agent):
    session = requests.Session()
    session.headers["User-Agent"] = user_agent
    return session


def sec_get_json(session, url):
    time.sleep(config.SEC_REQUEST_DELAY_SECONDS)
    response = session.get(url, timeout=config.HTTP_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def load_companies(session):
    rows = sec_get_json(session, SEC_TICKERS_URL).values()
    return {row["ticker"].upper(): to_company(row) for row in rows}


def to_company(row):
    return Company(row["ticker"].upper(), f"{int(row['cik_str']):010d}", row["title"])


def lookup_company(companies, ticker):
    company = companies.get(ticker.upper())
    if company is None:
        raise KeyError(f"{ticker} is not in the SEC ticker map")
    return company


def fetch_filings(session, watchlist, since):
    try:
        companies = load_companies(session)
    except Exception:
        log.exception("SEC ticker map failed")
        return [], list(watchlist)
    filings, failed = [], []
    for ticker in watchlist:
        try:
            filings.extend(company_filings(session, lookup_company(companies, ticker), since))
        except Exception:
            log.exception("SEC filings for %s failed", ticker)
            failed.append(ticker)
    return sorted(filings, key=lambda filing: filing.accepted, reverse=True), failed


def company_filings(session, company, since):
    submissions = sec_get_json(session, SEC_SUBMISSIONS_URL.format(cik=company.cik))
    return recent_filings(company, submissions["filings"]["recent"], since)


def recent_filings(company, recent, since):
    tracked = [to_filing(company, row) for row in sec_rows(recent) if row["form"] in config.TRACKED_FORMS]
    return [filing for filing in tracked if filing.accepted >= since]


def sec_rows(recent):
    columns = [recent[name] for name in SEC_COLUMNS]
    return [dict(zip(SEC_COLUMNS, values)) for values in zip(*columns)]


def to_filing(company, row):
    return Filing(
        ticker=company.ticker,
        company=company.name,
        form=row["form"],
        accepted=datetime.fromisoformat(row["acceptanceDateTime"]),
        description=filing_description(row["form"], row["items"]),
        url=filing_url(company.cik, row["accessionNumber"], row["primaryDocument"]),
    )


def filing_description(form, items):
    codes = [code.strip() for code in items.split(",") if code.strip()]
    if form == "8-K" and codes:
        return "; ".join(EIGHT_K_ITEMS.get(code, f"Item {code}") for code in codes)
    return FORM_DESCRIPTIONS.get(form, form)


def filing_url(cik, accession, document):
    return SEC_ARCHIVE_URL.format(cik=int(cik), accession=accession.replace("-", ""), document=document)


def form_label(form):
    return "Form 4" if form == "4" else form


def filing_text(filing):
    return f"{filing.company} filed {form_label(filing.form)}: {filing.description}"


def fetch_headlines(session, feeds, since, limit):
    headlines, failed = [], []
    for source, url in feeds.items():
        try:
            headlines.extend(fetch_feed(session, source, url))
        except Exception:
            log.exception("RSS feed %s failed", source)
            failed.append(source)
    overnight = [headline for headline in headlines if headline.published and headline.published >= since]
    return newest_unique(overnight, limit), failed


def fetch_feed(session, source, url):
    response = session.get(url, headers={"User-Agent": config.RSS_USER_AGENT}, timeout=config.HTTP_TIMEOUT_SECONDS)
    response.raise_for_status()
    entries = feedparser.parse(response.content).entries
    if not entries:
        raise ValueError(f"{source} returned no entries")
    return [to_headline(source, entry) for entry in entries if entry.get("title", "").strip()]


def to_headline(source, entry):
    return Headline(" ".join(entry["title"].split()), source, entry_time(entry), entry.get("link", ""))


def entry_time(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime(*parsed[:6], tzinfo=timezone.utc) if parsed else None


def newest_unique(headlines, limit):
    newest_first = sorted(headlines, key=lambda headline: headline.published, reverse=True)
    seen, unique = set(), []
    for headline in newest_first:
        key = headline.title.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(headline)
    return unique[:limit]


def load_classifier():
    try:
        from transformers import pipeline

        return pipeline("text-classification", model=config.FINBERT_MODEL, device=-1)
    except Exception:
        log.exception("FinBERT failed to load")
        return None


def score_texts(classifier, texts):
    if classifier is None or not texts:
        return [None] * len(texts)
    try:
        results = classifier(texts, truncation=True, max_length=config.FINBERT_MAX_TOKENS)
    except Exception:
        log.exception("FinBERT scoring failed")
        return [None] * len(texts)
    return [Sentiment(result["label"].lower(), float(result["score"])) for result in results]


def format_briefing(now, since, macro, scored_filings, failed_tickers, scored_headlines, failed_feeds):
    header = [f"**📈 Market Outlook · {now:%a %b %d, %Y}**"]
    sections = [
        header,
        macro_section(macro),
        filings_section(scored_filings, failed_tickers, since),
        headlines_section(scored_headlines, failed_feeds),
    ]
    return "\n\n".join("\n".join(section) for section in sections)


def macro_section(deltas):
    if not deltas:
        return ["**Macro**", "_Unavailable, see outlook.log_"]
    return ["**Macro**"] + [macro_line(delta) for delta in deltas]


def macro_line(delta):
    return (
        f"• {delta.label} (`{delta.series_id}`): {delta.value:.2f} "
        f"({signed_hundredths(delta.change)}) as of {delta.observed:%b %d}"
    )


def signed_hundredths(number):
    without_negative_zero = round(number, 2) + 0.0
    return f"{without_negative_zero:+.2f}"


def filings_section(scored_filings, failed_tickers, since):
    lines = [f"**SEC filings since {since:%a %H:%M} ET**"]
    lines += [filing_line(filing, sentiment) for filing, sentiment in scored_filings]
    if not scored_filings:
        lines.append("_No new filings._")
    if failed_tickers:
        lines.append(f"_Could not check {', '.join(failed_tickers)}, see outlook.log_")
    return lines


def filing_line(filing, sentiment):
    return (
        f"{sentiment_icon(sentiment)} **{filing.ticker}** {form_label(filing.form)} · "
        f"{filing.description}{sentiment_suffix(sentiment)}{link_markup(filing.url)}"
    )


def headlines_section(scored_headlines, failed_feeds):
    lines = ["**Headlines**"]
    lines += [headline_line(headline, sentiment) for headline, sentiment in scored_headlines]
    if not scored_headlines and not failed_feeds:
        lines.append("_No new headlines._")
    if failed_feeds:
        lines.append(f"_Could not read {', '.join(failed_feeds)}, see outlook.log_")
    return lines


def headline_line(headline, sentiment):
    return (
        f"{sentiment_icon(sentiment)} {escape_markdown(headline.title)} · _{headline.source}_"
        f"{sentiment_suffix(sentiment)}{link_markup(headline.link)}"
    )


def escape_markdown(text):
    return DISCORD_MARKDOWN.sub(r"\\\1", text)


def sentiment_icon(sentiment):
    return SENTIMENT_ICONS.get(sentiment.label, UNSCORED_ICON) if sentiment else UNSCORED_ICON


def sentiment_suffix(sentiment):
    return f" ({sentiment.label} {sentiment.score:.2f})" if sentiment else ""


def link_markup(url):
    return f" [link](<{url}>)" if url else ""


def split_message(text, limit):
    chunks, current = [], ""
    for line in text.splitlines():
        for piece in wrap_line(line, limit):
            candidate = f"{current}\n{piece}" if current else piece
            if len(candidate) > limit:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current.strip():
        chunks.append(current)
    return chunks


def wrap_line(line, limit):
    return [line[start:start + limit] for start in range(0, len(line), limit)] or [""]


def post_to_discord(session, webhook_url, chunks):
    for chunk in chunks:
        post_chunk(session, webhook_url, chunk)


def post_chunk(session, webhook_url, chunk):
    payload = {"content": chunk, "allowed_mentions": {"parse": []}}
    for attempt in range(1, DISCORD_ATTEMPTS + 1):
        response = session.post(webhook_url, json=payload, timeout=config.HTTP_TIMEOUT_SECONDS)
        if response.status_code != 429 or attempt == DISCORD_ATTEMPTS:
            break
        time.sleep(float(response.headers.get("Retry-After", 1)))
    response.raise_for_status()


def http_status(error):
    return error.response.status_code if error.response is not None else type(error).__name__


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(config.LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
        force=True,
    )


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Send the daily market outlook to Discord.")
    parser.add_argument("--dry-run", action="store_true", help="print the briefing instead of posting it")
    return parser.parse_args(argv)


def missing_settings(dry_run):
    required = {"FRED_API_KEY": config.FRED_API_KEY, "SEC_USER_AGENT": config.SEC_USER_AGENT}
    if not dry_run:
        required["DISCORD_WEBHOOK_URL"] = config.DISCORD_WEBHOOK_URL
    return [name for name, value in required.items() if not value]


def build_briefing(now):
    from fredapi import Fred

    since = lookback_start(now)
    macro_start = (now - timedelta(days=config.MACRO_HISTORY_DAYS)).date()
    macro = fetch_macro(Fred(api_key=config.FRED_API_KEY), config.MACRO_SERIES, macro_start)
    filings, failed_tickers = fetch_filings(sec_session(config.SEC_USER_AGENT), config.WATCHLIST, since)
    headlines, failed_feeds = fetch_headlines(requests.Session(), config.RSS_FEEDS, since, config.HEADLINE_LIMIT)
    log.info("Collected %d macro series, %d filings, %d headlines", len(macro), len(filings), len(headlines))
    classifier = load_classifier()
    scored_filings = list(zip(filings, score_texts(classifier, [filing_text(filing) for filing in filings])))
    scored_headlines = list(zip(headlines, score_texts(classifier, [headline.title for headline in headlines])))
    return format_briefing(now, since, macro, scored_filings, failed_tickers, scored_headlines, failed_feeds)


def deliver(chunks):
    try:
        post_to_discord(requests.Session(), config.DISCORD_WEBHOOK_URL, chunks)
    except requests.RequestException as error:
        log.error("Discord delivery failed (%s)", http_status(error))
        return 1
    log.info("Sent %d Discord message(s)", len(chunks))
    return 0


def run(args):
    missing = missing_settings(args.dry_run)
    if missing:
        log.error("Missing settings in .env: %s", ", ".join(missing))
        return 1
    log.info("Run started")
    chunks = split_message(build_briefing(datetime.now(EASTERN)), config.DISCORD_MESSAGE_LIMIT)
    if args.dry_run:
        print("\n\n----- message break -----\n\n".join(chunks))
        return 0
    return deliver(chunks)


def main(argv=None):
    args = parse_args(argv)
    setup_logging()
    try:
        return run(args)
    except Exception:
        log.exception("Run aborted")
        return 1


if __name__ == "__main__":
    sys.exit(main())
