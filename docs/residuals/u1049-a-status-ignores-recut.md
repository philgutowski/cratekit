---
title: crate swipe clips status --recut is accepted, cuts nothing and says nothing of the flag
found: at the review of #1316, U1049, 2026-12-02.
issue: no
---

**The mechanism.** `clips_cli.build` takes `--recut` beside any scope, and
`status` returns before any cut, so `crate swipe clips status --recut` exits 0
with the counts and no word that the flag was ignored. `--prune` beside
`status` behaves the same way by design.

**Measured cost.** Driven in the review: exit 0, `held_short` 2, nothing recut,
no warning. A person reads `held_short` and can run `--all --recut`; nothing
is lost.

**Closes when:** `status --recut` is refused or warns. Ledger only.
