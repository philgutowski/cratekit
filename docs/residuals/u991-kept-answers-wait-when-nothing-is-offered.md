---
title: A swipe apply with nothing offered leaves its kept and no effect answers waiting
found: at the build of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe apply` writes nothing when no row is offered and no stopped pass left a row to finish, the answers store included (`swipe/apply_cli.py`, `swipe/apply.py: apply`). So a dislike kept by a playlist of yours, or one whose row is already gone, stays `waiting` until some later pass offers a row, and only then reads `kept` or `no effect` with its reason. The conservative call: a kept answer is settled only behind the gate that shows it.

**Measured cost.** None to the library. The dislike is planned again on every run, and anything that reads the answers by state (the deck's waits, U986) sees it waiting longer than it is. Not driven against the deck.

**Closes when:** a person decides whether a pass with nothing to remove settles its kept and no effect answers without a gate, or behind a gate of their own. Ledger only.
