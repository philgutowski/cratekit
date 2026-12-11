---
title: A candidate accepted in review between the from-sets gate and its continue joins only on the next run
found: at the review of #1480, U1111, 2026-12-11.
issue: no
---

**The mechanism.** Since U1111 a continued `setbuild --from-sets` run writes
the picks its gate showed and searches nothing, so a neighbour left out as
ambiguous at the gate and then accepted with `review resolve` is not added on
that continue. Before U1111 the continue matched again, found the accepted
answer, refused stale, and a fresh answer added it.

**Measured cost.** Driven on the fixture: Quill with two exact hits is left out
at the gate, `t-quill-b` is accepted, and the continue applies without it; the
next fresh run on the anchor adds it ("reuse, add 1"), as the left out reason
says. At A263's size that next run rereads every set, over a thousand provider
calls. Nothing is lost or misreported; the brief asks for exactly this
behaviour.

**Closes when:** a continue rereads the review store's accepted answers for
the picks it left out (no provider call) and offers them as a changed write
set, or the left out reason names the cost of the next run. Ledger only.
