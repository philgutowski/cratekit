---
title: A run an earlier pass left waiting for a playlist now named as left stays waiting and shown
found: at the review of #1564, U1139, 2026-12-17.
issue: no
---

**The mechanism.** A playlist three passes in a row listed and left moves to `summary.owned_left` and the pass plans no new mark or twin run for it. A `sync mark --job` or `sync twins --job` run an earlier `--pairs` pass planned for it stays waiting at its gate: `sync_owned_step.plan_owned` plans it again in place (R-2669), so `owned_gates` and the menu bar app's approval window still show it.

**Measured cost.** Driven by the review over five `--pairs` passes: passes four and five named the playlist under `owned_left` while `owned_gates` showed its mark run waiting. One Approve does what the earlier pass offered, which is still a mark or twin the playlist owes; a set export's or an export's twin run is refused by `kept`.

**Closes when:** the owned step withdraws a waiting run whose job the pass names under `owned_left`, or the app hides it. Ledger only.
