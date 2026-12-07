# 3. Briefing content defaults

## Context
The spec leaves headline count, feed list and the meaning of change for monthly series open.

## Decision
- Headlines: newest 10 across all feeds, de-duplicated by title.
- Feeds: Yahoo Finance index headlines (`^GSPC`, `^DJI`, `^IXIC`), MarketWatch top stories, MarketWatch real-time headlines, CNBC US Top News. All are listed in `config.py`. Checked live on 2026-12-07: Yahoo's `/news/rssindex` and `/rss/topstories` return 404, and CNBC "Market Insider" had not updated in three weeks, so those were dropped.
- Macro delta: latest observation minus the previous one, for every series, shown with its date.

## Options considered
- 10, 15 or 25 headlines: 10 keeps the briefing short.
- Spec feeds only, or adding CNBC: CNBC adds coverage at no cost.
- Level only for `FEDFUNDS`, or one rule for all series: one rule is simpler.

## Consequences
`FEDFUNDS` delta is month over month. Feeds that move or fail are logged and skipped.
