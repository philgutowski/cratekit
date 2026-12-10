---
title: A landing dismissed from the menu's Older approvals, or refused before its answer was recorded and then answered elsewhere, is said imprecisely by the sync's ending
found: at the review of #1473, U1106, 2026-12-10.
issue: no
---

**The mechanism.** The sync's ending learns of the app's own answers only
through the approval window's `GateSession` (U1106). A Dismiss of an old
landing from the menu's Older approvals goes through `GateDismissal` instead,
so the next status reading says the landing was answered elsewhere, not
dismissed. And an answer the engine refuses before it records the decision
(the gate still listed) is remembered as refused, so if the same landing is
then answered from a terminal, the ending says it was refused in the app.

**Measured cost.** Not driven. Both are a sentence less precise than it could
be; neither says a gate waits that does not, and Details names the run.

**Closes when:** the Older approvals' Dismiss hands its result to the sync
model as the approval window does, and a refusal is remembered only when the
next reading shows its gate gone. Ledger only: wording, no wrong state.
