---
title: An approval with no plain summary shows its plan only under Details, so its Approve is asked with nothing of the plan in view
found: at the review of #1409, U1083, 2026-12-08.
issue: no
---

**The mechanism.** A gate `GateSummary` has no mapping for (every gate but the
landing and the swipe apply) used to show its facts in view. U1083 moves them
under the Details disclosure, closed by default, with one line saying the
approval has no summary there, and its confirm says the plain name, then
`This changes the rekordbox library.` when the gate writes. Nothing is lost
and nothing false is said, but the person approves a write with its plan one
click away.

**Measured cost.** Driven by the review on `run_show_other_verb`. No gate the
app opens today lacks a summary except one a person opens from Older
approvals or a status line, and the engine's own refusals stay the authority.

**Closes when:** each gate the app can open has a summary of its own, or the
window opens Details for a gate with none. Ledger only.
