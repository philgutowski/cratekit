---
title: A streamrip track with no lyrics may read as permanently unavailable
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** streamrip 2.1.0's `TidalClient.get_metadata` for a track
also requests its lyrics and catches only `TypeError`, while its request
helper raises `NonStreamableError("TIDAL: Track not found")` on any 404. If
the provider answers 404 for a track with no lyrics, as tidalapi's own lyrics
read expects, `offer` raises that and the track reads `unavailable-permanent`.

**Measured cost.** Read, not driven: the provider's answer was not asked and
the stand in makes no lyrics call. A track that exists would be quarantined
and never queued again.

**Closes when:** the offer reads the track's quality without the lyrics
request, or a not found from the lyrics call is told apart from the track's.
Ledger only.
