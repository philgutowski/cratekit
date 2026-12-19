---
title: A sync pass's account mirror runs under the pass's own call ceiling, which a whole mirror plan passes at the default of 500
found: at the review of #1630, U1159, 2026-12-19.
issue: yes
---

**The mechanism.** `sync_owned_step.plan_mirror` dispatches `crate organize --only mirror --if-writes` inside the pass's own command scope, and `provider_gate.command` hands a nested scope the outer one, so the mirror's plan spends what the pass has left of `[provider] calls_per_command`, 500 by default. The card asked for exactly this ("kept under the pass's ceilings"). The cutover records put a whole mirror plan at about 677 to 805 calls (sitting records at `docs/cutover.md` around the Refresh and A56 rows, and a ceiling stop at 500), and the app's Sync and the night pass raise no ceiling.

**Measured cost.** Driven on fakes only: with the pass's scope stopped at its ceiling, the mirror's row is a warn row ("the pass's call ceiling stopped it") and the pass's envelope carries the ceiling's continue line for the whole pass. Not driven on a real library, where a pass at the default ceiling would leave the account's INBOX and tree a pass behind every time, which the card exists to end; a live config with a raised `calls_per_command` does not pay it.

**Closes when:** the pass gives the mirror a ceiling of its own, or `sync land --pairs` raises its own ceiling by what the mirror is expected to cost, or Phillip decides the default; and the next attended pass reads the row. Earns an issue on the board bar's (c): the pass's mirror, the workflow the card exists for, cannot finish at the default.
