# Market Outlook

A weekday-morning US market briefing, sent to a Discord channel at 8:30 AM Eastern. Turn on Discord mobile notifications for that channel to get it on your phone.

Each briefing has three parts:

- **Macro**: latest value and change versus the previous observation for `DGS10`, `DGS2`, `T10Y2Y`, `VIXCLS` and `FEDFUNDS` (FRED).
- **SEC filings**: new `8-K`, `10-Q`, `10-K` and Form 4 filings for the watchlist since the previous weekday's run (since Friday 8:30 AM on Mondays), each scored for sentiment.
- **Headlines**: the newest 10 unique headlines from Yahoo Finance, MarketWatch and CNBC published in the same window as the filings, each scored for sentiment. Headlines without a publish date are skipped.

Sentiment comes from `ProsusAI/finbert` running locally on CPU. Everything is free: no paid APIs and no hosted LLMs.

## Files

| File | Purpose |
| --- | --- |
| `outlook.py` | The pipeline: fetch, score, format, send |
| `config.py` | Watchlist, macro series, feeds and limits. Edit this to customise |
| `.env` | Your secrets (copy from `.env.example`). Never commit it |
| `outlook.log` | Run log, created on first run |
| `tests/` | Offline test suite with every network call mocked |
| `docs/` | Glossary and decision records |

## 1. Get your keys

- **FRED API key** (free): create an account at <https://fredaccount.stlouisfed.org/apikeys> and request a key.
- **Discord webhook**: in your server, open the channel's settings, then *Integrations → Webhooks → New Webhook → Copy Webhook URL*.
- **SEC User-Agent**: your name and a contact email, for example `Jane Doe jane@example.com`. SEC requires this on every request.

## 2. Install on ethanhomelab (Ubuntu)

Python 3.11 or newer is required. Check with `python3 --version`. Ubuntu 24.04 ships 3.12. On 22.04, install `python3.11 python3.11-venv` and use `python3.11` in place of `python3` below.

Copy the project to the server (run this on the machine that has the folder):

```bash
scp -r market-outlook ethanhomelab:~/
```

Then on `ethanhomelab`:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
cd ~/market-outlook
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

Install `torch` from the CPU index **before** `requirements.txt`, so pip never downloads the CUDA build. Confirm it:

```bash
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

The version should end in `+cpu`, and the second value should be `False`.

Download the FinBERT model once (about 440 MB, cached in `~/.cache/huggingface`), so the first scheduled run does not have to:

```bash
python -c "from transformers import pipeline; print(pipeline('text-classification', model='ProsusAI/finbert', device=-1)('Revenue beat expectations'))"
```

## 3. Add your secrets

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Fill in `FRED_API_KEY`, `DISCORD_WEBHOOK_URL` and `SEC_USER_AGENT`. The script refuses to run, and logs which setting is missing, if any of them is empty.

## 4. Test it by hand

Print the briefing without sending anything (the Discord webhook is not needed for this):

```bash
cd ~/market-outlook
source .venv/bin/activate
python outlook.py --dry-run
```

Send it to Discord for real:

```bash
python outlook.py
echo "exit code: $?"
tail -n 30 outlook.log
```

Exit code `0` means the briefing was delivered. `1` means it was not: either a setting is missing or Discord rejected the message. `outlook.log` says which.

Run the offline test suite:

```bash
pip install -r requirements-dev.txt
pytest
```

## 5. Schedule it with cron

The job runs at 8:30 AM US Eastern on Monday to Friday, whatever timezone the server uses. First check that your cron supports `CRON_TZ`:

```bash
man 5 crontab | grep -c CRON_TZ
```

If that prints a number above `0`, open your crontab with `crontab -e` and add these two lines, replacing `ethan` with your username (`echo $HOME` shows the path):

```cron
CRON_TZ=America/New_York
30 8 * * 1-5 cd /home/ethan/market-outlook && /home/ethan/market-outlook/.venv/bin/python outlook.py >> /home/ethan/market-outlook/cron.log 2>&1
```

If it prints `0`, set the server clock to Eastern instead and leave out the `CRON_TZ` line. This changes the timezone for everything on the server:

```bash
sudo timedatectl set-timezone America/New_York
```

Check that the job is installed and has fired:

```bash
crontab -l
grep CRON /var/log/syslog | tail -n 5
tail -n 30 ~/market-outlook/outlook.log
```

`cron.log` holds anything printed before logging starts, such as an import error after a broken install.

## How failures are handled

| Failure | What happens |
| --- | --- |
| One FRED series fails | It is left out; the other series still appear |
| Every FRED series fails | The Macro section says *Unavailable* |
| One ticker fails, or is not in SEC's ticker list | Its filings are skipped and the briefing names it under *Could not check* |
| SEC ticker list fails | Every ticker is listed under *Could not check* |
| One RSS feed fails or returns nothing | The other feeds are used and the briefing names it under *Could not read* |
| Every feed is read but no headline falls inside the lookback window | The Headlines section says *No new headlines* |
| FinBERT fails to load or score | Items are sent without sentiment, marked ▫️ |
| Discord rate-limits a message | The script waits as Discord asks, up to 3 tries per message |
| Discord rejects the webhook | Exit code 1; the log records the HTTP status but never the webhook URL |

Every failure is written to `outlook.log` with a traceback.

## Customising

Edit `config.py`:

- `WATCHLIST`: tickers to check for filings. Any ticker in SEC's public ticker list works, ETFs such as `SPY` included.
- `MACRO_SERIES`: FRED series ids and their display labels.
- `RSS_FEEDS`: feed name and URL pairs.
- `HEADLINE_LIMIT`: how many headlines to include.

## SEC fair access

Every SEC request sends your `SEC_USER_AGENT` and waits 0.15 s first, which keeps the rate under 7 requests per second (SEC's limit is 10). A run makes one request for the ticker list plus one per watchlist ticker.

## Notes

- **Sentiment input**: each filing is scored from text such as *"Apple Inc. filed 8-K: Results of Operations and Financial Condition"*. Every input is truncated to FinBERT's 512-token limit.
- **Lookback**: SEC filing times are compared in UTC against a window that starts at the same Eastern wall-clock time on the previous weekday.
- **Holidays**: the job also runs on market holidays. On those days FRED values do not change.
