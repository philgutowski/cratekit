---
title: A sync pass with a failing row and no refusal behind it, beside the unasked write, still stops naming the export
found: at the second review round of #1209, U1014, 2026-12-01.
issue: no
---

**The mechanism.** When `sync all` queues nothing, the favourites write half refuses `outbound-export-required`, and another row fails with no refusal behind it (a hearts listing short against its count), `sync land` raises `sync all`'s refusal as it came, as before U1014, so the stop's first step is "export the collection from rekordbox", which the pass cannot take. The real failure is in the stop's detail.

**Measured cost.** Driven with the real adapter over a client declaring 5 hearts and serving 0. Whether the live provider ever serves none against a positive count is unmeasured; the live shape on record, 12 of 197 withheld, queues the hearts job and never reaches this path.

**Closes when:** the stop names the failing row, as a reason of its own. Ledger only, since the live input is unmeasured.
