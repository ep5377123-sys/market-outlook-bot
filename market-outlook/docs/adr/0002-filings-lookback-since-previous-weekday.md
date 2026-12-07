# 2. Filings lookback runs since the previous weekday run

## Context
The spec asks for filings from the last 24 hours. On Monday that misses everything filed Friday after 8:30 AM and over the weekend.

## Decision
The lookback window starts at the previous weekday at the same time: 72 hours back on Monday, 24 hours back on other days. Filing times use SEC's `acceptanceDateTime`.

## Options considered
- Since previous weekday run: nothing is missed.
- Strict 24 hours: matches the spec text but drops Friday afternoon filings.

## Consequences
Monday briefings can be longer, especially with Form 4 filings; Discord splitting handles the size.
