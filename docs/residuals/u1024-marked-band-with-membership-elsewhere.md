---
title: A marked file already in its chosen band reads no effect at swipe apply while its row sits in another band playlist
found: at review round one of #1243, U1024, 2026-12-01.
issue: no
---

**The mechanism.** `energies.plan_energies` reads `no effect, it is already in that band, set by hand` from the file's level and mark alone, and never reads the row's memberships. A pass that stopped after the file write and before the membership commit, or a membership moved in rekordbox, leaves the row in its old band, and the answer settles without moving it.

**Measured cost.** Driven by writing level 7 and a mark onto a file whose row is in Med, then a High answer: no effect, row still in Med. The producer, a pass stopped between the file write and the commit, was not driven. The next `crate route resort` files the row by the file's level, so the band is put right at the next organize.

**Closes when:** the in band check also plans the memberships and moves a row whose memberships differ. Ledger only.
