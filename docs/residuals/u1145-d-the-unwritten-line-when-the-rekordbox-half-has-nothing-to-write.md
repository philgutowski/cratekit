---
title: A pair plan whose rekordbox half has nothing to write is still said to have it approved and unwritten
found: at the review of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** The account gate's `rekordbox half` fact, the `sync-pair-unwritten` warning and the status line are said whenever `sync.pair.rekordbox` is answered `apply` and the account gate waits, whatever the plan holds for rekordbox. A plan with only account changes is told that `skip` writes the rekordbox half alone; skip then writes nothing on rekordbox and ends `sync-pair-nothing`.

**Measured cost.** Driven at round one on fixtures: the words are true of the gate but promise a write of nothing. No row is touched and nothing is lost.

**Closes when:** the line is said only when the approved rekordbox half has something to write, or says when it has none. Ledger only: a wording point.
