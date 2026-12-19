---
title: Under a night at the hour of 1,000 a pass that spent more than about 300 calls leaves the mirror a whole plan the hour then stops, spending the rest of that hour with nothing kept
found: at the review of #1648, R-2828, 2026-12-19.
issue: no
---

**The mechanism.** R-2828 raised the default `[provider] night_calls_per_hour`
to 1,000, so the account mirror's own ceiling under `sync night`, held to that
hour, holds a whole plan. `_night_short` in `src/cratekit/cli/sync_owned_step.py`
skips the mirror when that ceiling or the night's remainder is below the last
whole plan's calls, but it never weighs what the hour has left after the
pass's own work. At 600 the ceiling check caught every case; at 1,000 a pass
that spends more than about 300 calls (about 195 for an 805 call plan) leaves
the hour short of a whole plan, and the mirror is planned and stopped by the
hour's line.

**Measured cost.** Driven on R-2826's fake stand with a 700 call whole plan
recorded and a pass that spent 450: the mirror spends 550 calls, stops as
`provider-budget` with nothing kept, and 1,000 of the night's 1,200 are gone,
so the next firing that night skips it as `mirror-night-too-small`. At the
old 600 the same firing spent nothing on it. The warn row names when the hour
frees, which is true, though that night the night's remainder then keeps it
from running. A real night pass spending 300 or more before the mirror was
not driven, so how often it happens is unmeasured; the night passes on
record spent tens of calls on a pass with nothing new.

**Closes when:** `_night_short` also skips the mirror when the hour's room,
read off the gate as the plan would be paced, is below the last whole plan's
calls, said on the row as the hour's line. Ledger only: no data is lost and
the row says what stopped it.
