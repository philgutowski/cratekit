---
title: A split's gate can miscount the INBOX rows that move when INBOX's places have gaps and hold a folder of a person's own
found: at the review of #2034, U1248, 2026-12-29.
issue: no
---

**The mechanism.** `split._inbox_moves` seats each playlist to be made after
the highest place in INBOX, and the binding seats it at the count of rows plus
one. With gaps the second can fall before a held folder, whose slot among the
rest is then another, so the rows named and the rows moved differ by one.

**Measured cost.** 40 random INBOXes with gaps set by raw SQL: 5 plans differed
from the write, at least one moving a row the gate had not named. The final
order was right in every one. 30 more with gaps left by Cratekit's own
`remove_playlist_node` gave none, so no producer is known.

**Closes when:** the plan seats a new playlist where the binding does, or the
binding's place is not read by the order. Ledger only.
