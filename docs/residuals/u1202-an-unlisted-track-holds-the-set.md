---
title: A track a set's playlist counts and does not list, that Cratekit did not add, keeps the set waiting until it is taken off
found: at the build of #1734, U1202, 2026-12-22.
issue: no
---

**The mechanism.** The provider can count a track it withdrew and no longer
list it. Where the outbound ledger records that Cratekit added it, the set
step asks about it by its identifier and files the set without it, named. One
a person added by hand is in no record, so all that is known is a count one
higher than the list, and `set_proof` waits, saying how many it cannot name.
Where a track Cratekit added was withdrawn too, that one is taken to be the one
counted, the plan saying so, and a hand added one behind the same count is not
named.
A set made before U1202 kept no names in the ledger, so a track that has left
its playlist is named there by its identifier alone.

**Measured cost.** Such a set stays at the account root until the track is
taken off the playlist by hand. Not driven on the live account.

**Closes when:** the listing can name what it withholds. Ledger only.
