---
title: Where a skipped sync read two tracks Tidal lists with no title or artist and two others as having traded places on Tidal, the places it says are owed are held at the next sync, and Tidal's last order is undone
found: at the review of R-3115, #1935, 2026-12-26.
issue: no
---

**The mechanism.** Which of two that traded places a person moved is a guess, so the order a skipped sync keeps goes on saying both are owed rekordbox's place (`pairs.OrderLeft.owed`), and the next sync, finding nothing moved since, holds them.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 3, 4, 2 with 3 and 4 served with no title; rekordbox put to 4, 3, 2, 1, Tidal to 3, 4, 2, 1, and a sync skipped rekordbox; rekordbox put back and a sync skipped rekordbox; Tidal put to 4, 3, 2, 1 and a sync skipped rekordbox. Both sides end 2, 1, 3, 4 once they read, where before R-3115 they ended 4, 3, 2, 1. A whole sync in place of the last skipped one ends 4, 3, 2, 1. With the last whole sync in another order, 1, 3, 2, 4, it departed from Tidal's order before R-3115 too, so the fault is in what is kept. No track is lost.

**Closes when:** a trade a skipped sync read is kept as one, or its rows are owed no place. Ledger only: the guide says a guess among others that moved keeps rekordbox's place.
