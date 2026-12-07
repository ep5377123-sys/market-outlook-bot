# Glossary

- **Briefing**: the full daily text sent to Discord, made of three sections: Macro, Filings, Headlines.
- **Macro series**: a FRED series in the watch set (`DGS10`, `DGS2`, `T10Y2Y`, `VIXCLS`, `FEDFUNDS`).
- **Delta**: latest observation of a macro series minus the observation before it. For daily series this is day over day; for `FEDFUNDS` it is month over month. The date of the latest observation is shown with it.
- **Watchlist**: the configurable tickers whose SEC filings are checked.
- **CIK**: SEC Central Index Key, a 10-digit zero-padded company id, looked up from SEC's public company tickers JSON.
- **Tracked form**: one of `8-K`, `10-Q`, `10-K`, `4` (Form 4).
- **Lookback window**: the period a filing must be accepted in to appear. It starts at the previous weekday's run time (Friday 8:30 ET on Monday, otherwise 24 hours before).
- **Headline**: an RSS item title from a configured feed, published inside the lookback window. The briefing keeps the newest 10, de-duplicated by title; undated items are dropped.
- **Sentiment**: FinBERT label (`positive`, `negative`, `neutral`) with the model's confidence, from input truncated to 512 tokens.
- **Chunk**: one Discord message of at most 2,000 characters; the briefing is split into chunks on line boundaries.
