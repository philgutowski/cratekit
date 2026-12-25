---
title: A pair whose Tidal playlist holds a place no listing shows is left out of every sync while a track a skipped sync put there is gone from it
found: at the review of R-3067, #1881, 2026-12-25.
issue: no
---

**The mechanism.** `pair_held._doubted` has a list without such a track read again on every page past the first track, however
long ago the pair was written. A video at a place the count and the listing leave out moves every later place by one, so that
read never agrees and the pair is left out as served stale. Before R-3067 it was asked for six hours alone.

**Measured cost.** Driven by the review on a fake with a hidden first place: the pair was still left out 31 hours on, a track
added since not synced either. Nothing is written. Whether Tidal gives a video such a place is not measured (R-2989).
Taking the row out of rekordbox ends it.

**Closes when:** R-2989 is measured, or six hours on such a list is read as before. Ledger only: its input is not known to exist.
