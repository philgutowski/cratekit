---
title: Three of U1027's pack guards are held only by their source text, and one by nothing
found: at the review of #1247, U1027, round two, 2026-12-01.
issue: no
---

**The mechanism.** In `Pack.dealOnce` (`src/cratekit/swipe/web/pack.js`), the
`run.stop` check after `fetchRow`, the put back of the named ids when a deal
throws, and taking them out while the deal is in flight are pinned only by
`tests/test_swipe_web.py`'s text assertions, since the browser scenarios are
run by hand and not collected. `this.released.delete(row.content_id)` on a
write is pinned by nothing. Only the first `run.stop` release, round one's
defect, is held by a behaviour scenario, `switch_midfill`.

**Measured cost.** None driven. Removing the second check stores a row under
the old source after a switch, hidden and unreleased until the next switch.

**Closes when:** a browser scenario drives each, or the pack's logic gains a
Node test the suite collects. Ledger only.
