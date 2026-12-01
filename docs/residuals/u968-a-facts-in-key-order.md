---
title: The menu bar app's gate window shows a gate's facts in key order, not in the order the verb showed them
found: at the build of #1087, U968, 2026-12-01.
issue: no
---

**The mechanism.** `GateScreen.facts` reads `run show`'s `gate.shown` through Foundation's JSON decoding, which keeps no key order, so the window lists the facts sorted by name. The terminal's `run show` prints them in the order the verb showed them (U961 keeps that order in the run record as JSON text), and `crate --output json` writes them in that order too.

**Measured cost.** Not driven on a person: every fact is shown, only in another order, so a plan's `count` and `digest` can sit apart from its `items`. Nothing is hidden and nothing is answered differently.

**Closes when:** the app decodes `shown` with an order keeping reader, or `run show` carries the order as a list of names. Ledger only.
