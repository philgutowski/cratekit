---
title: Dismiss is offered only on an older gate that offers abort, so the landing without vocals and both pairing gates can only be opened
found: at the build of #1303, U1041, 2026-12-02.
issue: no
---

**The mechanism.** The Older submenu's Dismiss answers `abort` (`MenuSummary.dismissOption`), and three declared gates offer none: `sync.land.without-vocals` (`go`, `stop`) and `sync.pair.account` and `sync.pair.rekordbox` (`apply`, `skip`). Answering `stop` or `skip` was not taken as the same abandonment, since `skip` on a pairing gate lets the run go on to its other side. So such a gate gets Open... only, and stays in Older until it is answered in the gate window or retired by `crate run retire`.

**Measured cost.** An older gate of those three cannot be cleared from the menu in one step; it stays counted in `Older (N)`. Nothing is written or lost. Not driven on a real record.

**Closes when:** each gate's declaration names its own no answer and Dismiss sends that one, or Phillip decides these three keep Open only. Ledger only.
