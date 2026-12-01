---
title: crate audit vocals ends with internal-error when the swipe answers store is not a database
found: at review round one of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** `vocals.mytags.hand_answers` opens the store with no guard for a file that is not SQLite, so garbage bytes there raise past both `metadata mytags-vocals` and the new `audit vocals`, exit 1, where a refusal naming the store belongs. A wrong schema version already refuses as `swipe-store-unusable`.

**Measured cost.** Driven at review round one by writing garbage over a real store; no producer known.

**Closes when:** `swipe.store.open_store` refuses an unreadable file under `swipe-store-unusable`, for every caller. Ledger only.
