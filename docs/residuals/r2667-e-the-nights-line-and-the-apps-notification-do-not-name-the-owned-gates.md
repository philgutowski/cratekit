---
title: The night's line and the app's notification do not name the owned gates waiting
found: at the review of #1514, R-2667, 2026-12-12.
issue: no
---

**The mechanism.** A night pass and the app's Sync now leave an owned whole playlist's mark and twin waiting at their gates (`summary.owned_gates`, R-2667), and the app's approval window lists both runs. The night's record and line (`cli/sync_night.py`) and the app's notification and sync sentences (`SyncPairs` in `app/Sources/CrateEngine/SyncPass.swift`, and `SyncSaid.swift`) read `summary.pairs` and not `summary.owned_gates`, so they say nothing of them.

**Measured cost.** Not driven in the app: a DJ sees the gates in the approval window with no notification naming them.

**Closes when:** the night's record and line and the app's notification name the owned gates waiting.
