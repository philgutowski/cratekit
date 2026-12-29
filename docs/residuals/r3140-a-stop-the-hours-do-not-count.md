---
title: The hours since a pair's last sync miss a sync that stopped at a removal, and the check before the write misses every stopped one
found: at the review of R-3140, #1965, 2026-12-27.
issue: no
---

**The mechanism.** The plan's sentence counts a sync that stopped since the last one on record where it kept its order or a
track it asked for (`hours_since_write`). One that stopped at its removal request alone keeps neither. The check before the
write counts no stopped sync of an earlier run at all, its words being out of R-3140's scope.

**Measured cost.** Driven by the review on fakes through `sync pair`. A sync stopped at a removal one hour ago, the last whole
one eleven: the plan says `its last sync on record was 11 hours ago`, true of the record alone. The last whole sync eighteen
hours ago and one stopped at its add eight: the check says 18 hours and the next plan 8. The pair, the step and what is
recorded are right in each.

**Closes when:** a stopped removal records its moment and the check counts what the plan does. Ledger only: words over a pair
already left alone, and the first needs a new record.
