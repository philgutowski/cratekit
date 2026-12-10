---
title: A pair run left waiting is planned and rehearsed again on every pass, a disposable copy of the database each time
found: at the review of #1447, U1095, 2026-12-10.
issue: no
---

**The mechanism.** `crate sync land --pairs` plans an unanswered pair run
again in place (U1089) and then rehearses its rekordbox half under that run
(`cli/sync_pair_step.rehearse`) whenever the rule requires one. A pair plan
that changes what a twin holds and waits unanswered across several passes is
therefore rehearsed on each, each rehearsal copying the database into a
scratch area and removing it. The verdict and the record are the same each
time.

**Measured cost.** Driven at the review: an extra copy and its integrity
check per pass, removed after; nothing written live, no wrong verdict. Not
timed on a real library.

**Closes when:** the pass reads an equal rehearsal of the same digest and
today's write code before it rehearses again, or Phillip says the copy is
cheap enough. Ledger only.
