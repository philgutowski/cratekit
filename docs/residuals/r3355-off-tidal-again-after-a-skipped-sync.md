---
title: A track the last whole sync put on Tidal, put back there and into rekordbox by a sync that skipped Tidal, then taken off Tidal again, comes back
found: at the review of R-3355, #2090, 2026-12-30.
issue: no
---

**The mechanism.** A sync that skips Tidal puts the row back in rekordbox for the put back, and no snapshot moves. `t3` taken off Tidal after it, the next plan finds a row the snapshot never held and reads it as put in by a person (`plan_pair`, `readded`). R-3281 tells its own row only where a sync had taken the row out.

**Measured cost.** Driven on fakes through `sync pair`: both off by hand, `t3` back, a sync with Tidal skipped, `t3` off Tidal: both sides end 1, 2, 4, 3, where before R-3355 they ended 1, 2, 4. It ended so before too where the snapshot held a date. Taken off once more it goes. After a sync that skipped rekordbox instead, R-3355 ends right and the code before it did not.

**Closes when:** the row a sync puts in is kept as that sync's own whoever took the one before it out. Ledger only: it needs a skipped sync, and no track is lost.
