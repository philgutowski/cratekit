---
title: Where a sync only found a stopped sync pair's order finished, sending Tidal no move, a Tidal order a person makes that Tidal stood in earlier is still undone
found: at the build of R-3061, #1875, 2026-12-24.
issue: yes
---

**The mechanism.** The six hours past which an earlier order is a person's count from `OrderLeft.finished_at`, which only moves sent and read back say (`pair_write.order_left`). Where every move the stop sent had landed, the finishing sync sends none and has a list alone, which may be an old one while Tidal stands half way through those moves. So it says no time, and such an order is nobody's until a whole sync, which puts the owed one back. A sync since that found Tidal in another order it had left ends the time the same way.

A rule that took such a list where Tidal was not known to have stood in its order was built and taken out: a snapshot lets go of every order from before it, and the review drove a half done order into rekordbox through that.

**Measured cost.** Driven on fakes through `sync pair`: Tidal put to 2, 1, 4, 3 and synced with rekordbox skipped, rekordbox to 4, 3, 2, 1, the sync stopped at its last move, which landed; a sync that skips a side; seven hours on Tidal put to 1, 2, 3, 4: both sides end 4, 3, 2, 1 and are said synced, as before R-3061. No track is lost.

**Closes when:** the time is also said by a list read in the owed order six hours past the last move any stop sent, which no list from before them can be, counted from that reading and not again at each sync after it; driven through `sync pair`, with a half done order still never leading. An issue: the order a person made is undone and the pair said synced.
