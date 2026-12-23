---
title: A later vocabulary row a person deletes is offered again at every upgrade, and doctor names it until then
found: at the build of #1754, U1208, 2026-12-22.
issue: no
---

**The mechanism.** `crate taxonomy upgrade` adds the rows named in
`LATER_ROWS` to a `[vocabulary.discogs]` table a copy already holds. A copy
that never had such a row and a copy whose person deleted it read alike, so
the deleted row is planned again, and doctor names it. R-980 is the same cost for
a whole class or bucket.

**Measured cost.** Driven by the planner: a row deleted after the upgrade is
back in the next plan. Nothing is written without the gate's answer, and
editing the row's tag to another folder keeps it for good, which
`docs/GUIDE.md` says. What a person cannot say is that the word is to stay
unmapped. A first row deleted from the table is not affected, and neither is
an emptied table.

**Closes when:** a row can say its word is left unmapped on purpose, a change
to the loader's rule that every tag names a folder. Ledger only.
