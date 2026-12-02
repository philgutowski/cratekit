---
title: A phone paired again with its old id left unrevoked still splits that one person's deal
found: at the review of #1342, U1058, 2026-12-02.
issue: no
---

**The mechanism.** Pairing again mints a new phone id and leaves the old one live until `crate swipe phones --revoke` names it. `deck.order` regroups rows by every phone not revoked, so the old id's standing answers inside their waits and its unanswered deals are dealt after the rest to the new id (`src/cratekit/swipe/deck.py`, `_groups`).

**Measured cost.** Driven by the round one review: with an unrevoked old id in the history, 500 of 500 random deals to the new id differed from the one phone order; with it revoked, none did. Nothing is hidden, only dealt later, and the guide now says to revoke the old id.

**Closes when:** a pairing can name the phone it replaces and revokes it, or the regrouping reads only phones synced within some window. Ledger only.
