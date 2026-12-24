---
title: A track whose own add landed and raised, taken off in rekordbox, comes back later where Tidal lists it with no title at the next sync
found: round one's review of R-3026, #1842, 2026-12-24.
issue: no
---

**The mechanism.** A track Tidal lists with no title or artist is never read as taken off (R-1264), so
the sync that would take it off leaves it there and records the pair as synced with it on the
account's side. Once it reads again it is in the account's base and missing from rekordbox, whose base
never held it, so it is added there.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026: 3 asked for, landed and
raised, taken off in rekordbox, listed with no title for one sync, then whole. The sync after put 3
back in rekordbox. It needs the failure, the removal and the unread listing at that one sync.

**Closes when:** a pair with such a track unread is not recorded as synced, or what the write said
outlives that snapshot. Ledger only: three rare things in a row, and taking it off again holds.
