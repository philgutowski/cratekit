---
title: A set playlist redate recorded from the account and a person then emptied is filled again by the backfill
found: at the review of #1489, R-2638, 2026-12-11.
issue: no
---

**The mechanism.** Since R-2638 `export set`'s backfill fills a recorded
INSPIRATION set whose ledger holds no added or refused track and whose account
playlist holds none (`_left_empty` in `src/cratekit/export/set_cli.py`).
`playlist redate --account` (U1105) records a set playlist found on the account
with an empty ledger (`record_found_set_playlist`), so if a person then takes
every track off it, the ledger cannot tell it from an apply broken on its first
add, and the next backfill offers to put its set job's tracks back.

**Measured cost.** Driven at the review with `record_found_set_playlist` called
directly and the playlist emptied on the fake account: the gate showed
`recorded empty, filled here` for the set and an apply put four tracks back.
Not driven through `playlist redate --account` end to end. The gate names the
set before anything is written, so a person sees it and can abort; nothing is
lost.

**Closes when:** a set recorded from the account is told apart in the ledger
(say, recorded with the tracks it held), so the backfill fills only a playlist
`apply_set` made. Ledger only: the write is shown at its gate first.
