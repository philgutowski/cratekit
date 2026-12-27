---
title: With no stopped sync, a track added to Tidal over an old list that Tidal relinks to another release before the next sync, which does not match it, still has the order made in rekordbox undone
found: at the review of R-3126, #1950, 2026-12-26.
issue: no
---

**The mechanism.** `pair_plan._stood_before` asks a whole list to hold every track the add sent, by the id it sent. Where Tidal has moved that track to another release by the next sync and the sync does not take the two for one, the list holds no track so added, reads as one from before the add, and is judged as it was before R-3126.

**Measured cost.** Driven on fakes through `sync pair` by the review, the same before R-3126 and after: the next sync takes the order Tidal stood in before the add for a person's and has both sides in it, the track added once more beside its other release. No track is lost. It takes a relink in the minutes or hours between two syncs.

**Closes when:** such a list is asked about by the entry the add made and not the id. Ledger only.
