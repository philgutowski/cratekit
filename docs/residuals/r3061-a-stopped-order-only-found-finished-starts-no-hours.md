---
title: Where a sync only found a stopped order finished after a second stop, a Tidal order a person makes that Tidal stood in earlier is still undone
found: at the build of R-3061, #1875, 2026-12-24.
issue: yes
---

**The mechanism.** The six hours past which an earlier order is a person's count from `OrderLeft.finished_at`: a write that moved Tidal and read it back, or a list on the way the last stop's moves went, in an order Tidal is not known to have stood in before (`pair_plan._moves_shown`). A finishing sync that sent Tidal nothing over any other list says no time, since after a second stop an old list can show the first one's order while Tidal stands half way through the second's moves. With no time such an order is nobody's until a whole sync, which puts the owed one back.

**Measured cost.** Driven on fakes through `sync pair`, COUNTS. In each the pair ends in the order rekordbox was put to and is said synced, as before R-3061. No track is lost.

**Closes when:** the time is also said by a list read in the owed order six hours past the last move any stop sent, which no older list can be, counted from that reading and never again at each sync after it; driven through `sync pair`, with the half done order of a second stop still never leading. An issue: the order a person made is undone and the pair said synced.
