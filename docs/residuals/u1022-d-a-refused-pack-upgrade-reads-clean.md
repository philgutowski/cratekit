---
title: A pack upgrade the browser refuses for space leaves the deck loading for ever while History reads Ready offline with no tracks
found: at the review of #1238, U1022, 2026-12-01.
issue: no
---

**The mechanism.** Version 2 of the phone's pack (`swipe/web/pack.js`, `upgrade`) moves each clip into its own store inside the upgrade transaction, which needs room for a second copy while it runs. A refusal aborts the upgrade, every later open fails, and `usage` reads an empty pack as `Ready offline: 0 tracks, 0.0 MB` over rows it could not read; the deck asks for no deal.

**Measured cost.** Driven by making `put` throw QuotaExceededError inside the upgrade over a version 1 pack of five. The browser's own refusal was not produced, so reachability is unmeasured; the candidate is a phone already at its space cap when the new version arrives.

**Closes when:** a failed open says so on the deck and in History, and offers to clear the pack (the answers are kept apart and lose nothing). Ledger only.
