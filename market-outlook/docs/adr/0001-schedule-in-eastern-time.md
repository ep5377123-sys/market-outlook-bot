# 1. Schedule in Eastern time with CRON_TZ

## Context
The briefing must arrive at 8:30 AM Eastern on weekdays. Cron uses the server clock, and Eastern time shifts between EST and EDT.

## Decision
The crontab sets `CRON_TZ=America/New_York` and runs `30 8 * * 1-5`. The script runs every weekday, including NYSE holidays.

## Options considered
- `CRON_TZ=America/New_York`: correct all year, no server change.
- Assume the server is set to Eastern: breaks if the server timezone changes.
- Fixed 13:30 UTC: one hour late during EDT.
- Skipping NYSE holidays: needs a holiday list updated every year.

## Consequences
Holiday briefings still arrive; macro deltas may show no change on those days.
