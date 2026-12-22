---
title: With the labels module off, open label-release review items still show under review-open
found: at the review of #1677, U1188, 2026-12-22.
issue: no
---

**The mechanism.** `crate status --owed` leaves out `label-held` while the
labels module is off, but `review-open` counts every declared queue, so an
open item in the `label-release` queue, filed while the module was on, still
shows as `review-open ... crate review list --queue label-release`.

**Measured cost.** None false: `crate review list --queue label-release` runs
with the module off and shows the items, so the count and the command are true.
Whether a module that is off should hide its review queue too is a call the
brief does not make; the conservative reading shows what is open.

**Closes when:** Phillip decides whether a module's review queue follows its
toggle. Ledger only.
