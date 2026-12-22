---
title: An approval given over a plan that only adds still applies after a rehearsal of the same digest that moves held rows
found: at the review of #1683, U1180, 2026-12-22.
issue: no
---

**The mechanism.** An approval is bound to the gate's digest. `inbox refill`,
`intake inspiration` and `adopt apply` leave a playlist's gaps out of that digest
and keep them in the rehearsal's alone (`rehearsal_ask.rehearsal_digest`,
`adopt.apply_cli.rehearsal_digest`), so a gate shown and approved at no change
answers the same digest as the plan that renumbers a held row once a gap opens.

**Measured cost.** Driven on a fixture with `inbox refill`: approved at 0 changes,
a gap opened, the act refused `rehearsal-required` as it should be, `--rehearse`
run, and the act on the old approval then applied and renumbered one held row. The
change was rehearsed, so the rule held; only the count the person read was old. The
refusal says to answer the gate again, and nothing enforces it. `adopt apply` reads
the same way and was not driven.

**Closes when:** the approval is bound to the count of changes the screen showed, or
the gate asks again when it moved. Ledger only: nothing unrehearsed is written.
