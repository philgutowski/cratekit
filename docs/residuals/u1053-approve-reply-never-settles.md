---
title: An automatic Approve whose reply never settles while Sift stays open is not sent again until the browser fails the request
found: at the review of #1328, U1053, 2026-12-02.
issue: no
---

**The mechanism.** While the request is in flight the digest is kept as sent and not refused, so later status reads in the same page send nothing; only when the fetch fails does the attempt count as refused and the next read send it again. A reopen sends it again at once (U1053's fix).

**Measured cost.** Driven by the round two review with an approve route that never answers: one Approve over six status reads, the answers waiting at the gate meanwhile. Whether a real WebKit request to a Mac that vanished without a reset ever fails on its own is unmeasured.

**Closes when:** the Approve request carries a timeout after which the attempt counts as refused. Ledger only.
