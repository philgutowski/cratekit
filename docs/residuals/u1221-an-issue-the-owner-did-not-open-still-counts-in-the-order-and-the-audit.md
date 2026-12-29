---
title: An issue the owner did not open is never offered, and still counts in the order the queue offers cards, in the audit and in the ready label
found: at the review of #2003, U1221, 2026-12-29.
issue: no
---

**The mechanism.** U1221 lists a card the owner did not open with why and never offers it. Four smaller readings in `scripts/board.py` still take every issue: `build_graph` counts it among the cards another one releases, which is what `next` and `cloud` rank by; `repointed_residuals` compares its title to the ledger, so `audit` can exit 2 on it; a sync gives a unit card of that kind the ready label; and `next`, when no other card is ready, says every open unit waits on another one under the line that lists it.

**Measured cost.** Driven on made up issues: the order of two cards changed, the audit printed a contradiction, the label was written. The card offered is still the owner's and nothing of the other body is printed. All 1,266 issues on the live board on 2026-12-29 were the owner's, so no live board shows it. All four predate the unit but the last line.

**Closes when:** those four read only the cards the owner opened. Ledger only: nothing is lost, no card is offered that should not be, and no live card is of this kind.
