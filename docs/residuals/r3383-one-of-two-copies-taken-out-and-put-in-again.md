---
title: One of two copies of a row taken out and put in again reads as an addition, so a track taken off Tidal after it, with no sync between, comes back once
found: at the second review of R-3383, #2105, 2026-12-30.
issue: no
---

**The mechanism.** `pair_plan._copies_added` reads a copy no sync has seen, beside one that a sync has, as put in since. Tidal gives no moment of a removal, so nothing says the copy came before the track went.

**Measured cost.** Driven on fakes through `sync pair`: 3 held twice at the last whole sync, one copy taken out and put in again, `t3` taken off Tidal. The next sync puts `t3` back, where the unchanged code took both copies out. With a sync between, it stays off, and so it does taken off once more. A single row taken out and put in again ends so already, as ruled at R-3354. Whether rekordbox gives a row dragged to another place a new membership was not measured: the fixtures renumber it. If it does, a drag does the same, to a single row too.

**Closes when:** a sitting reads whether a drag in rekordbox keeps a row's membership, or Tidal says when a track was removed. Ledger only: it undoes a removal once, and no track or file is lost.
