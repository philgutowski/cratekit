---
title: setbuild --from-playlist orders greedily, so it can name a broken key step or a vocal clash another order of the same pool would avoid
found: at the build of #1572, U1143, 2026-12-18.
issue: no
---

**The mechanism.** `setbuilder.order.order` places one track at a time, the
best that fits by key step and tempo toward the shape, and never searches the
orders of the pool. A pool whose only unbroken path starts with a track the
tempo score ranks lower can reach a track with no neighbour one place on the
wheel, and the step after it is then named broken although another order
holds none. The vocal lookahead parts strong vocals while more strong vocals
are left than clean tracks to part them, which covers a pool placed whole,
but a pool far larger than the set is judged by every track left, not by the
ones the length will place.

**Measured cost.** Not driven on a real pool. Every broken step and every
clash is named in the answer, so nothing is hidden, but an order can carry
one more named step than the pool needs.

**Closes when:** a bounded search over the next few places, or a repair pass
that swaps two placed tracks to remove a named step, is measured on a pool a
session built, if Phillip's listening of an order asks for it. Ledger only:
the answer names every step it could not keep.
