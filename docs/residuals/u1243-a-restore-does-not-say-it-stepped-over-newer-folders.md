---
title: A restore with no stamp does not say how many newer unfinished folders it stepped over
found: at the second review round of #2028, U1243, 2026-12-29.
issue: no
---

**The mechanism.** The default walk steps over folders that carry no marker, up
to 47 of them since U1243 where it was 7, and `ResolvedSnapshot` carries only the
stamp it chose. The plan and the gate name that stamp and say nothing of the
newer folders above it.

**Measured cost.** Driven over real folders: with 47 unmarked ones above it, the
good snapshot is returned as a plain stamp. The stamp is a date, so a person
reading the gate can see its age.

**Closes when:** the restore's plan says how many newer folders carry no marker.
Ledger only.
