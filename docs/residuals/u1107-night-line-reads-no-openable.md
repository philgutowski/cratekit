---
title: The night pass's next line offers the approval window for a pair run answered in part even when it has no gate open
found: at the review of #1474, U1107, 2026-12-10.
issue: no
---

**The mechanism.** `sync_night.py`'s nothing new `next` line says to answer the pair run or Approve it in the menu bar app's approval window for any `pair_run`, never reading `summary["pairs"]["openable"]`, which U1107 added. For a run answered in part with no gate open, which no approval window lists, it repeats the sentence U1107 removed from the app.

**Measured cost.** Not reached: the review drove four candidates through the real `sync pair` verb (the plan moved after the rekordbox answer alone, both gates answered, the account gate still open, the list moved with the hold kept) and none produces a run answered in part with no gate open; U1107's own test builds that record by hand. The app and `summary["pairs"]["message"]` say it right.

**Closes when:** the night line reads `openable` and, for a run with none open, names `clears` instead of the approval window. Ledger only: no producer was found.
