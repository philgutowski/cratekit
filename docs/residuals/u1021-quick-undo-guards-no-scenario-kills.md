---
title: Quick Undo and pause guards that kill no browser scenario
found: at the review of #1236, U1021, 2026-12-01.
issue: no
---

**The mechanism.** Reverting any of these passes every scenario in `tests/browser/swipe_app.cjs` (both review rounds measured them): the fallback to `putBack` when `TrackQueue.restore` refuses, which Delete on the last card, Look again, Undo reaches every time; `reset` releasing and clearing the card kept for a quick undo; the CSS rule that swaps the pause and play icons; the toast when the quick Undo finds its answer already sent; the bar's `z-index`, which a real tap on a short phone needs; the dismissals in `api.onUnpaired`, `choose`, the History row and the button handler, each covered by another; the `busy` half of the click guard; the visibility test inside `resume`, dead since the one hidden caller passes `hidden`; `resume` ignoring which clip is loaded; `offerUndo` clearing the old timer; `restore` checking the id. Two assertions in `quick_undo_guards` (the next answer dismissing the bar, History taking it) run after the bar is already gone for another reason.

**Measured cost.** None driven today; each is a claim no test holds.

**Closes when:** a scenario drives each, or a guard shown unreachable is removed; the `putBack` fallback is reachable and stays. Ledger only.
