---
title: After one stopped sync pair alone, an order a person made since is still judged against the snapshot where that stop skipped rekordbox or owed no order
found: at the build of R-3038, #1849, 2026-12-24.
issue: yes
---

**The mechanism.** R-3038 measures a change of order from what the last sync or stop left, and leaves one stop alone, with no sync that skipped a side since the snapshot, judged as it was, which its card asks. Where that stop skipped rekordbox its record folds nothing, and a Tidal order it did not leave is known to be a person's, but who leads is then told from the snapshot (`plan_pair`, `_order_stopped`). A stop that wrote rekordbox and owed Tidal no order keeps no order at all.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`. A pair synced as 1, 2; 3 added and rekordbox put to 2, 3, 1, the sync skipped rekordbox and stopped before a move; Tidal put to 1, 3, 2: the next sync left both sides 2, 3, 1. A pair synced as 1, 2, 3; Tidal put to 1, 3, 2 and 4 added last in rekordbox, that sync wrote rekordbox and stopped at its add; rekordbox put to 4, 3, 2, 1: the next left both sides 4, 1, 3, 2. No track is lost.

**Closes when:** a stop alone keeps the order it left on each side as a sync that skipped a side does, and each is judged against it, driven through `sync pair`. An issue: the pair is said to be synced and the order a person made is undone.
