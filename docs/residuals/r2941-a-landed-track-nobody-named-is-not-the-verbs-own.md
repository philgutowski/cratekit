---
title: A track an unconfirmed add did land is found on the playlist by the rerun and never recorded as one the verb added, so a prune leaves it
found: while building R-2941, #1794, 2026-12-23.
issue: no
---

**The mechanism.** An unconfirmed track is recorded neither as added nor as refused.
The rerun reads it on the playlist and has nothing to add, and nothing says who put
it there, so `export set` and `export playlist` leave it unrecorded, as they leave
one a person added by hand.

**Measured cost.** Driven through `export set` on the stand in: the rerun writes
nothing, the set holds all three tracks and its record names two. A later
`--prune` never takes the third off; it is named as left, to be taken off by hand.
Before R-2941 the same track was recorded as refused, with the same end.

**Closes when:** the ledger keeps what an add left unconfirmed, and the next read of
that playlist that shows it records it as the verb's own. Ledger only.
