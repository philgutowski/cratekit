---
title: A revoked phone's waiting answers still stand and would be applied
found: at the review of #1157, U993, 2026-12-01.
issue: yes
---

**The mechanism.** Revoking a phone refuses it on every route from then on, but its answers already recorded and `waiting` stay in the store, and `crate swipe verdicts --state waiting` lists them.

**Measured cost.** Driven: revoke, then `swipe verdicts`. `crate swipe apply` (#1155) landed beside this unit and reads every waiting answer, so a dislike made on a phone before it was revoked as lost can still remove a track at the next apply; not driven through `apply`.

**Closes when:** a revoked phone's waiting answers are settled `kept` with a reason at the revoke, or the applier skips them, with a test through `swipe apply`. It earns an issue: rows and files can be lost (board bar a), before #1158 applies answers with nobody at the gate.
