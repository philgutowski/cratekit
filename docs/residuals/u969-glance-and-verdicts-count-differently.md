---
title: The menu bar's swipe line counts only the answers an applier settles, while crate swipe verdicts lists every waiting answer, and neither says which it counts
found: at attended sitting 115, 2026-12-01, U969's read back of the installed app (#1088).
issue: no
---

**The mechanism.** The menu shows the glance's `swipe.waiting`, read by `cratekit.swipe.status.read`, which counts only the answers an applier settles (a dislike, a favourite, a vocals answer, a genre) and leaves out a like, a skip and an energy answer. `crate swipe verdicts --state waiting` lists every answer in the waiting state. Both are right by their own rule, and neither line names its rule, so a reader comparing them sees a gap with no reason.

**Measured cost.** At 21:40Z the menu read 48 waiting and the verdicts listing 123. Read again by kind at 01:45Z on 2026-12-02: the listing held 203 waiting (64 skip, 42 vocals, 38 genre, 28 like, 23 energy, 7 dislike, 1 favourite) and the glance 88, exactly the vocals, genre, dislike and favourite rows. No count is wrong; the cost is a reader's confusion.

**Closes when:** the menu line, or the verdicts listing, says which answers it counts (for example "88 to apply" beside "203 waiting"). Ledger only.
