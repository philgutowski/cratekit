---
title: An order a person made is undone by the next sync pair where a sync or a stop since the snapshot skipped rekordbox
found: at the mutation table of R-3025, #1841, 2026-12-24.
issue: yes
---

**The mechanism.** Who changed the order is told by holding each side against the pair's snapshot
(`pair_merge.merge`), and a sync that skipped rekordbox moves no snapshot, though it wrote its order
to the account. So the account's order, which that sync sent, reads as a person's and leads over one
made in rekordbox since. The other way about, a stop that skipped rekordbox stands over an earlier
one that wrote it, so an order made on Tidal that leaves the snapshot's own tracks in their order
reads as no change, and the order the first stop wrote to rekordbox leads.
Not R-1414 or R-1415, which are pairs whose account order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3025. With no failure at
all: rekordbox put to 1, 3, 2 and synced with rekordbox skipped at its gate, then to 3, 2, 1: the next sync
said the pair synced and left both sides 1, 3, 2. After two stops: 2, 4, 3, 1, 5 in rekordbox, then
Tidal put to 5, 1, 2, 3, 4: the next sync left both sides 2, 4, 3, 1, 5, where after the first stop alone
the Tidal order holds. No track is lost.

**Closes when:** the order each side is judged against is what the last sync or stop is known to have
left there, whichever side it skipped, driven through `sync pair`. The first stop's order alone is
not it: `test_an_order_made_in_rekordbox_after_a_sync_past_the_first_stops_own_order_leads` pins
where that is wrong. An issue: the pair is said to be synced and the order a person made is undone.
