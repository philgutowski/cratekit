---
title: After a restore of a swipe apply, the same band answered twice and still waiting offers to move the track again
found: at the review of #2097, R-2415, 2026-12-30.
issue: no
---

**The mechanism.** An energy answer of no effect stays waiting. A restore puts a membership back with the time it was first made, so the waiting answer reads as given after it.

**Measured cost.** Driven: a track dragged to Low, Medium answered and applied, Medium answered again (no effect, waiting), then `crate restore run` of the session. The next plan offers Low to Med again. The last answer did say Medium and the gate names the move, so nothing is written unseen.

**Closes when:** an answer of no effect is settled when a pass reads it, or Phillip confirms the last answer is meant to stand. Ledger only.
