---
title: The binding's move out of INBOX still lowers the Seq of a removed row above it, though the order leaves removed rows alone
found: at the review of #1521, U1119, 2026-12-12.
issue: no
---

**The mechanism.** `inbox rotate` moves a batch into Old through the
binding's `move_playlist`, whose close up of the old parent lowers every row
above the moved one by one, a removed row included. U1119's renumbering never
touches a removed row, but the close up before it already has; the
confinement check allows it, since INBOX is a parent a node left.

**Measured cost.** Driven by the review on a fixture: a removed row at `Seq` 4
reads 3 after one batch moves out. rekordbox does not show a removed row, so
nobody sees it. The behaviour predates U1119.

**Closes when:** the move sets the parent and position itself, or the brief's
"removed rows keep their Seq" is read as the renumbering's alone.
