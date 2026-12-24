---
title: A track a sync with rekordbox skipped put on Tidal itself, taken off in rekordbox since, comes back, read as added on Tidal by a person
found: at the review of R-3037, #1848, 2026-12-24.
issue: yes
---

**The mechanism.** The snapshot dates each track Tidal listed. A track taken off both sides and put
back in rekordbox is added to Tidal by the next sync. With rekordbox skipped at its gate that sync moves no
snapshot, so the older date still stands, and the add's own, later, reads as a person putting it back
(`plan_pair`, R-990's rule). R-3037 forgets the date a stopped write kept of a track a later sync asks
for; the snapshot's own is not touched.

**Measured cost.** Driven on fakes through `sync pair`, with no stop at all, the same before R-3037. 5 synced
whole and dated, taken off both sides, put back in rekordbox, a sync with rekordbox skipped, then 5
taken off in rekordbox: the next sync puts it back there and leaves it on Tidal, and says it was added
on the account. Four of four, the row flagged or gone outright, clocks level or a minute apart. Taken off once more
after that, it stays off.

**Closes when:** the date the snapshot holds of a track such a sync asks Tidal for is forgotten too.
Earns an issue by the board bar's (b): the gate names as a person's an add Cratekit made.
