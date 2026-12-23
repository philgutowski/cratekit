---
title: A second write of one process to a playlist with an unconfirmed track goes on from a list that may lack it
found: round one's review of R-2941, #1794, 2026-12-23.
issue: no
---

**The mechanism.** After a stale read back the adapter goes on from what it knows
landed, so the later requests of one export are not refused over its own adds. A
track that landed with no name is not in that list, and a later `sync pair` in the
same process records what the adapter remembers as the account's side.

**Measured cost.** Driven on the stand in, two syncs on one adapter: the pair left
pending, then a fourth track added. The snapshot lacks the third track, and that
track taken off on the account is put back. No producer: a command is a process, and
neither `sync land` nor the phone's service applies the pair write twice in one.

**Closes when:** `sync pair` records its account side from a reading made in its own
run, or a process is found that writes one playlist twice. Ledger only.
