---
title: A revoked phone's waiting answers still stand and would be applied
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** Revoking a phone refuses it on every route from then on, but its answers already recorded and `waiting` stay in the store, and `crate swipe verdicts --state waiting` lists them.

**Measured cost.** Driven: revoke, then `swipe verdicts`. Nothing applies answers at this head; once `crate swipe apply` (#1155) lands, a dislike from a phone revoked as lost would still remove a track.

**Closes when:** the applier's card decides whether a revoked phone's waiting answers apply, and settles them `kept` with a reason if not. Ledger only, for #1155.
