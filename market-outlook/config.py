import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

FRED_API_KEY = os.getenv("FRED_API_KEY", "")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")
SEC_USER_AGENT = os.getenv("SEC_USER_AGENT", "")

TIMEZONE = "America/New_York"
LOG_FILE = PROJECT_DIR / "outlook.log"

MACRO_SERIES = {
    "DGS10": "10Y Treasury",
    "DGS2": "2Y Treasury",
    "T10Y2Y": "10Y-2Y Spread",
    "VIXCLS": "VIX",
    "FEDFUNDS": "Fed Funds",
}
MACRO_HISTORY_DAYS = 120

WATCHLIST = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA", "SPY"]
TRACKED_FORMS = {"8-K", "10-Q", "10-K", "4"}
SEC_REQUEST_DELAY_SECONDS = 0.15

RSS_FEEDS = {
    "Yahoo Finance": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EDJI,%5EIXIC&region=US&lang=en-US",
    "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
    "MarketWatch Live": "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
    "CNBC": "https://www.cnbc.com/id/100003114/device/rss/rss.html",
}
RSS_USER_AGENT = "Mozilla/5.0 (compatible; market-outlook/1.0)"
HEADLINE_LIMIT = 10

FINBERT_MODEL = "ProsusAI/finbert"
FINBERT_MAX_TOKENS = 512

DISCORD_MESSAGE_LIMIT = 2000
HTTP_TIMEOUT_SECONDS = 30
