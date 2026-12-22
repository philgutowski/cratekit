---
title: analyze adopt's vox filing over rows that are all left alone is read but not driven
found: at the review of #1662, U1169, round one, 2026-12-22.
issue: no
---

**The mechanism.** `analyze adopt` files the rows gaining the vox My Tag through
the same derivation as `route resort`. Before the fix round, a derivation whose
every reading was left alone refused `rebuild-derivation-empty`; the fix round
made it an answer that places nothing, which `route inbox` is driven through.
The vox filing path's own report of such rows, listed as refused or as nothing
to file, was read in the source and not driven.

**Measured cost.** Not driven: it needs a visit where every row gaining vox is
a separator, which is unmeasured and unlikely.

**Closes when:** a test drives `analyze adopt` with a separator gaining vox
beside none other. Ledger only.
