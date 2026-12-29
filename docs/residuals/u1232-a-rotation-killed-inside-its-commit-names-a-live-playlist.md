---
title: A rotation killed between naming its removals and its commit leaves a record naming a playlist that is still there
found: at the second review of #2014, U1232, 2026-12-29.
issue: no
---

**The mechanism.** `apply_rotation` writes the names of what it removes to the
session record just before the commit, so a kill just after the commit never
leaves a removal that reads as a person's. A kill between the two leaves the
names with nothing removed. An ordinary refusal takes them back.

**Measured cost.** Driven with a real kill: the playlist stays, and the next
rotation plans it again. If the person deletes it by hand first, the next landing
that brings its account playlist a track makes it again. Nothing is lost.

**Closes when:** the next run settles such a record against the library.
Ledger only.
