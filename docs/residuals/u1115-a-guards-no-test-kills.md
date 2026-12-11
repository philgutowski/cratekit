---
title: Three guards of the held pair reads kill no test, and no test holds a stopped pair's misses
found: at the second review round of #1510, U1115, 2026-12-11.
issue: no
---

**The mechanism.** In `SyncedReads.keep` (`sync/removed_kept.py`) the carry over of another verb's fields asks the prior entry's `reader` to match and leaves out the module's own keys (`_OWN`); neither condition is reached by a test, since `READER` is one constant and no test reads a held read that did not name every track. `_unread_stop` in `sync/pair_cli.py` adds its "left out unread" clause only when pairs were left out, and no test reads the message of a stop in discovery with none left out. A pair stopped part way keeps the misses it was told (`pair_screen.plan`'s `whole()`), and no test reads a stopped pair's miss back in the next plan.

**Measured cost.** None measured. The review's mutations M6, M7 and M9 left 407 tests passing; its driven run of a stopped pair's misses showed the next plan asking only the row not yet asked, as intended.

**Closes when:** a test reads a carried entry under a bumped reader and under a read naming fewer tracks, a test reads a discovery stop's message, and a test reads a stopped pair's miss reused. Ledger only.
