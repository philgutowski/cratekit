---
title: setbuild --from-sets reads any refusal of the Extended Mix ask as no Extended Mix, and takes the original
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** `from_sets.matched` asks for a neighbour with no named version as the Extended Mix first and, when that row is unmatched, as the original. An unmatched row is any of `export set`'s refusals: no hit, several exact candidates, a full page, an ambiguous title, an unreadable row. So two exact Extended Mix tracks (an album and a compilation copy) make the playlist take the original.

**Measured cost.** Driven at the review with two exact Extended Mix hits: the close playlist got the original, with nothing left out and no warning; the item's `asked_as` now says `original`. A live provider answer with duplicates was not driven, though `docs/cutover.md` records the same track on an album and a compilation.

**Closes when:** the fallback runs only when the Extended Mix search found no exact candidate at all, and any other refusal is named on the gate.
