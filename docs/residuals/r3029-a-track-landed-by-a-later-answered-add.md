---
title: A sync pair served its old list more than six hours after the first answered add that left a track not known records the pair without it though a later add landed it since
found: at round one's review of R-3029, #1843, 2026-12-24.
issue: no
---

**The mechanism.** `doubted_since` keeps the time of the first answered add that left a track out
since the pair's snapshot, and a later answered add that leaves it out again does not start it anew.
Otherwise a track Tidal refuses would hold the pair for as long as syncs leave it not known, which
#1843 forbids. So a later add that does land it is doubted only for what is left of the first's six
hours, and not at all once they are past.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3029: 3 refused at one
add whose read back failed, landed by a second three or seven hours later whose answer left it out,
and the old list served past the first's six hours. The pair is said to be synced without 3 and the
order owed is undone. No track is lost. It needs two adds of one track left not known and an old
list.

**Closes when:** a refusal is told from a landing by more than time. Ledger only: the two
requirements of #1843 meet here, and the bound was the one kept.
