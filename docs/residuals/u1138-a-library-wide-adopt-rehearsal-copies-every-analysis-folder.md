---
title: A library wide adopt rehearsal copies every analysed row's analysis folder, with its size named but no ceiling
found: at the build of #1563, U1138, 2026-12-17.
issue: no
---

**The mechanism.** `crate analyze adopt --library --rehearse` scopes every
active row of the collection, and `rehearsal_scoped.carry_analysis` copies
each analysed row's folder under `share/PIONEER/USBANLZ` into the area beside
the database copy, so the copy grows with the library. The screen names what
was copied and its size, and the area is removed after, but nothing refuses a
copy larger than the volume can spare before it is made.

**Measured cost.** Not driven on a real library: the fixtures hold a handful
of rows. The visit's own adopt scopes INBOX / Analyze, a landing's rows, so
the cost lands only on the whole library audit Phillip asks for by name.

**Closes when:** the area measures the folders it would copy first and
refuses, naming the size and the room, when they would not fit, or the
library scope rehearses on its database alone with a refusal for rows whose
reading the copy would lack. Ledger only.
