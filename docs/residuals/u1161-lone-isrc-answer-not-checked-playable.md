---
title: The provider's ISRC lookup answers a lone track without asking whether it plays, so a mirror row is linked to a track whose add is then refused
found: at the review of #1636, U1161, 2026-12-19, round two.
issue: no
---

**The mechanism.** `TidalAccount.match_track` (`src/cratekit/modules/outbound/tidal_reads.py`, the `len(tracks) == 1 and not agree` return) hands back the one track an ISRC names before `_among` reads `_streamable`, and `identify` passes `agree=False` for every row with a database ISRC. A new mirror row whose ISRC names only a track the provider will not play is linked to it, its add is refused and recorded refused. U1161 checks every answer it takes on a withdrawn row's rematch, but not a row's first match, which is the matcher's rule and out of the card's scope.

**Measured cost.** Driven by the round two review through the test client: a lone withdrawn track came back from `match_track`. Since U1161 the row heals by itself: the next run reads the refused track withdrawn, matches again and names the row unmatched, so the cost is one refused add and one run of `refused before`. Whether the live provider serves a lone unplayable track for an ISRC is unmeasured.

**Closes when:** a lone ISRC answer the provider will not play is no match, as `_among` already treats one of several. Ledger only: nothing false is kept, and the next run names the row.
