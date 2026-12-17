---
title: The clear's and the resort's rehearsals carry the whole session log, which no test shows either needs
found: at the review of #1563, U1138, 2026-12-17.
issue: no
---

**The mechanism.** `inbox analyzed --rehearse` and `route resort --rehearse`
open the area with `history=True`, copying the library's `sessions` folder,
since the hand copies a sitting built carried the library state with its
history (sitting 116). Review round one's M4 and M5, `history=False`, passed
every test: on the fixtures neither verb reads a session record.

**Measured cost.** A copy of the session log on every such rehearsal, its
size on the real library unmeasured; the screen names it under the library
state's size.

**Closes when:** a sitting's rehearsal by flag reads the library state's size,
and either a verb is shown to read the log (a test then pins it) or the two
verbs drop `history`. Ledger only.
