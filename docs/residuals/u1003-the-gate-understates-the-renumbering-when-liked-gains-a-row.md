---
title: The gate's memberships renumbered is too low when Liked gains a row after one the same pass removes
found: at the review of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** The plan counts the memberships the removal renumbers before
anything is written, and the Liked and Disliked commit lands before the
removal, so a row Liked gains after a member the removal takes is renumbered
too and was not counted.

**Measured cost.** Driven at review: rows 1 and 2 liked, then row 1 disliked
and row 3 liked; the plan says 3 renumbered, the rehearsal and the live pass
renumber 4. The rehearsal's true figure is on the same gate.

**Closes when:** the plan counts the renumbering over the memberships as the
marks will leave them. Ledger only.
