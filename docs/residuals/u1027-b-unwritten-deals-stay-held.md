---
title: A dealt track the pack never wrote, for a clip that would not load or a refused space, stays held fourteen days
found: at the review of #1247, U1027, 2026-12-01.
issue: no
---

**The mechanism.** `Pack.dealOnce` (`src/cratekit/swipe/web/pack.js`) now names
as released a dealt track it dropped because the source changed (U1027's round
one). A track dropped because `fetchRow` could not load its clip, or because the
browser refused the space (`QuotaExceededError`), is not named: the Mac keeps it
as dealt to that phone and holds it for `swipe.unanswered_days`. Releasing a
track whose clip will not load would deal it again at once and fail again, so
the conservative call kept today's hold.

**Measured cost.** Not driven. A clip that fails to load is rare (the deal
deals only rows with a clip, U993), and the refused space case stops dealing.

**Closes when:** a deal tells the Mac which tracks it could not take, with a
rule for a clip that keeps failing. Ledger only.
