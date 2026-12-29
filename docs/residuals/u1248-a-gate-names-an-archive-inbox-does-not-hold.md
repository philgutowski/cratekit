---
title: The rotation, landing and split gates say INBOX reads "then Archive" when INBOX holds no Archive folder
found: at the review of #2034, U1248, 2026-12-29.
issue: no
---

**The mechanism.** `inbox_order.order_said`, for a landing's and a split's
gate, and `rotate_cli._order_said` take the folder's name from the taxonomy's
`[intake_old]`, never from what INBOX holds, so a library whose Archive is not
made yet is told of one in the order line.

**Measured cost.** Driven on the three verbs over an INBOX with no Archive
folder: a folder is named that is not there. The order written is right, and
the rotation's own screen says beside it that Archive is absent and not needed.
No decision rests on the words.

**Closes when:** the line names Archive only when INBOX holds it or the run
makes it. Ledger only.
