---
title: A named playlist whose pass already landed is told to land it by continuing that pass
found: at the review of #1660, U1167, 2026-12-22.
issue: no
---

**The mechanism.** `sync all --only` refuses a playlist an earlier pass took
(its intake job succeeded) and names that pass's `crate sync land --pass-run
RUN` as the way it lands. It reads the job alone, not the pass's land run, so a
pass that already landed and waits only for its mark is told the same.

**Measured cost.** Driven by the round two review with a stand in landing:
following the step ends on "the pass listed nothing to download", nothing
written. The words are false, the step harmless. A real landing was not
driven, so the reachability on a real library is unmeasured.

**Closes when:** the refusal reads the holding pass's land run and, when it
landed, says it landed and waits for its mark (`crate sync mark`). Ledger only.
