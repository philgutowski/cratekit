---
title: The menu bar app's approval window shows no row a pair sync kept as relinked or withdrawn
found: at the review of #1490, U1112, 2026-12-11, round one.
issue: no
---

**The mechanism.** `GateSummary.pairs` in
`app/Sources/CrateEngine/GateSummary.swift` lists a pair's adds, removes and
acquires only, so the `relinked` and `withdrawn` items and the screen's two
headings U1112 added reach the window's Details alone, never its headline.

**Measured cost.** Read, not driven: no Swift toolchain in the container. A
person approving from the window is not told why a track gone from Tidal was
not removed, though nothing is written that the window does not show.

**Closes when:** the window lists each kept row under its own line. Ledger only.
