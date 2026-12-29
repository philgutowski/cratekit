---
title: The count of Tidal tracks that move is asked again where rekordbox is skipped, and no sync is known where it differs
found: at the review of #2006, U1224, 2026-12-29.
issue: no
---

**The mechanism.** R-3131 gives Tidal another order where rekordbox is skipped, so `pair_orders.account_moves` takes `rekordbox` and counts that one. `pair_screen.per_pair` and the closing message pass it, and dropping it there fails no test through the verb. The `order` item of the account gate counts the first order whatever was answered.

**Measured cost.** None found. Over the 87 tests of the unread added and later order suites the two counts were compared at every call and never differed, since R-3131 moves the place of an added track alone, which is no track that moves. The function itself is held by a test.

**Closes when:** a plan is found whose two orders move a different number of held tracks, and the item, the row and the message are tested on it, or the parameter is taken out of the counts. Ledger only, by the board bar.
