---
title: A disliked favourite the hearts job downloaded is matched by artist and title alone, and a miss settles for good
found: at the review of #1166, U1002, 2026-12-01.
issue: no
---

**The mechanism.** `swipe unheart` takes each version's provider id and ISRC
from the download report `removed.downloaded` reads, and that reader names no
report for a file the hearts job downloaded (`account_playlists._named`
returns None for a hearts job). Such a version is matched by its folded
artist and full title alone. When the account spells the artist differently
(a guest artist on one side only), nothing matches, the gate says the account
hearts no disliked favourite, and answering it settles the version
(`swipe/unheart.py`, `plan`).

**Measured cost.** Driven by the reviewer on a fixture: the heart stays on the
account, and no later pass asks again. How often the live library's hearts
downloads differ in artist spelling is unmeasured. The heart staying is the
conservative direction, never a heart wrongly taken.

**Closes when:** the hearts job's downloads are named in the session records
with their provider id and ISRC, or a miss stays queued. Ledger only.
