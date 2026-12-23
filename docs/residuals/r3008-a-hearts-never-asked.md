---
title: `sync removed` offers a row on the hearts' list alone, which is never asked about past its start
found: at the review of #1824, R-3008, 2026-12-23.
issue: no
---

**The mechanism.** A heart keeps a track, so an offer rests on the hearts as on every synced
playlist. `read_hearts` in `src/cratekit/sync/removed.py` reads them once and asks nothing, so a
list from before a heart was put on, as long as the count, lacks it.

**Measured cost.** Driven on a stand in, before R-3008 and after: a track taken off its playlist and
hearted was offered on the old hearts. No provider was seen serving hearts so.

**Closes when:** the hearts are asked past their start where a row would be offered, as the playlists
are. Ledger only: the state was never seen, and the row still stops at its gate.
