---
title: Four quick Undo and pause guards kill no browser scenario
found: at the review of #1236, U1021, 2026-12-01.
issue: no
---

**The mechanism.** Reverting any of these passes every scenario in `tests/browser/swipe_app.cjs`: the fallback to `putBack` when `TrackQueue.restore` refuses, `reset` releasing and clearing the card kept for a quick undo, the CSS rule that swaps the pause and play icons, and the toast when the quick Undo finds its answer already sent. The fix round dismisses the bar on a source change, which leaves the fallback reachable only by a race.

**Measured cost.** None driven today; each is a claim no test holds.

**Closes when:** a scenario drives each, or the guard is removed as unreachable. Ledger only.
