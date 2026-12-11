---
title: crate sync removed offers a track whose withdrawal the catalogue lifted while the playlist still lacks it, since it keeps no record of what it kept as withdrawn
found: at the review of #1495, R-2650, 2026-12-11, round one.
issue: yes
---

**The mechanism.** `_by_the_service` in `src/cratekit/sync/removed.py` asks
`RemoteAccount.track_offered` on every run and keeps a removed track only
while the catalogue says it no longer offers it. U1112's pair sync carries a
track it kept as withdrawn (`kept_off`, `KEPT_BEFORE`) and never asks about it
again; `sync removed` keeps no such record, so a withdrawal the catalogue later
lifts, while the account playlist still lacks the track, reads as a person's
removal on the next run and is offered at `sync.removed.confirm`.

**Measured cost.** Driven by the review on the fake account only: a track
kept withdrawn on one run and offered on the next once the fake offered it
again, the listing unchanged. Whether the real catalogue reinstates a track
without putting it back on the playlist is unmeasured. The keep folders still
protect a track any playlist under them holds, and the branch is stricter than
`main`, which offered it on the first run.

**Closes when:** it earns an issue by the board bar's first cost, unmeasured as R-2650 was. `sync removed` records each track it kept as withdrawn or
untold by the catalogue (not by a failed read), keeps it on every later run
without asking, and lets the record go once a synced playlist lists it again.
