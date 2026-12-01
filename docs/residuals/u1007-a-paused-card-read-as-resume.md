---
title: A building session's Paused comment reads as a dead hold, so the queue offers paused work as resume
found: at the review of #1202, U1007, 2026-12-01.
issue: no
---

**The mechanism.** `cloud_state` in `scripts/board.py` reads any session heading it does not know as a hold. #1083 and #1085 each end on a building session's `**Paused.**` of 2026-11-30, so after eight hours `board.py cloud` lists both as `resume ... the session is gone` and offers them first.

**Measured cost.** On 2026-12-01 the queue offered both paused cards to new threads; the review replayed their real comments on base and branch alike. Whether a pause meant "do not take" was not asked.

**Closes when:** a pause is carried by the `on-hold` label U1015 added, which the queue already honours, or the skill's heading table names `Paused` with its meaning and the reader honours it, or building sessions stop posting it. Ledger only: it needs a decision on what a pause means before it is a card.
