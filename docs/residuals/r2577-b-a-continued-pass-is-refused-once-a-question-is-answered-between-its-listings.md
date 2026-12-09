---
title: A continued pass's listing is refused once a leftover question is answered between its two listings
found: at the review of #1436, R-2577, 2026-12-09.
issue: no
---

**The mechanism.** `intake missing --run` writes a run's list and refuses
rather than replaces one that holds anything else (`_written_or_refuse` in
`src/cratekit/intake/missing_cli.py`). Since R-2577 a run's list also holds
the leftovers log's entries answered for the other version, read afresh at
each listing, so answering such a question between a pass's first listing
and `sync land --pass-run`'s relisting changes the list and the relist is
refused `intake-list-unusable`. The class predates R-2577: answering one of
the run's own questions between two listings refuses the same way.

**Measured cost.** Driven by the review through `intake missing --run`
twice over one run with a rejection between. The continued pass stops at
its listing naming the changed list; moving the old list aside and running
again lists both. Rare: the crate-sync skill answers the pass's questions
before the marks, and a continuation follows a stop.

**Closes when:** a relist takes the rows an earlier list of the same run
already holds as fixed (for a joined row, its `playlist` provenance) and
joins only what is new to a list of its own, or refuses naming the answer
that changed it. Ledger only.
