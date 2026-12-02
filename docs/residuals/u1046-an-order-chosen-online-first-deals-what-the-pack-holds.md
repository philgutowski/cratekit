---
title: An order chosen online first deals the tracks the pack already holds, in that order, before the library's own newest or oldest
found: at the review of #1312, U1046, 2026-12-02.
issue: no
---

**The mechanism.** Choosing Newest added or Oldest added calls `queue.reset`, which takes the deck from the pack at once, sorted by `added`, and the pack asks the Mac for a deal in the new order only once it is short of its size. So a full pack of shuffled tracks plays first, in date order among themselves, and the deals in the new order come after it. A pack held from before this unit carries no `added` on its rows, so those tracks sort as having no day, last, until they are answered and dealt again.

**Measured cost.** Driven by the review on a scratch copy of the browser suite: a pack of 12 filled under Shuffle from 60 tracks, Newest chosen online; the first 12 cards were the pack's own, newest first, then the library's newest. Nothing false is said, and offline this is what the card asks. The order is right within what the phone holds, not across the library, until the pack turns over.

**Closes when:** a change of order made where the Mac answers lets go of the pack's unanswered tracks, as a source switch does, or awaits one deal in the new order before the deck is taken again. Ledger only: no data lost, nothing false said, no workflow blocked.
