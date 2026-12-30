---
title: A track put back on Tidal after the sync that put it there, then taken out of rekordbox with nothing left to say when, comes back once
found: at the review of R-3355, #2090, 2026-12-30.
issue: no
---

**The mechanism.** The snapshot now says when Tidal dated a track the last whole sync put there (`pairs.Pair.own_dated`), so a later date reads as a put back. Where rekordbox deletes the row outright, nothing says whether it went before the put back or after, and a track with either time unknown stays (U202). It is the rule a track the snapshot had dated already met.

**Measured cost.** Driven on fakes through `sync pair`: 3 and 4 put in by hand and synced; `t3` taken off Tidal and put back there; row 3 taken out of rekordbox, gone outright; both sides end 1, 2, 4, 3, where before R-3355 they ended 1, 2, 4. The gate names it, and taken out once more after that sync it goes. 18 of 2160 random histories, and the same state is left by a row taken out first, which R-3355 is about: a track lost there.

**Closes when:** something rekordbox keeps says when a membership it deleted went. Ledger only: no track or row is lost, and the track is named.
