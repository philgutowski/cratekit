---
title: A landing with --jobs refuses a hand made playlist of a planned name rather than adopting it
found: at the build of #1664, U1171, 2026-12-22.
issue: no
---

**The mechanism.** The card asks that a hand made INBOX playlist of the planned name be adopted. `inbox split` adopts it; `intake land --jobs` refuses `inbox-split-name-held` instead (`split.refuse_hand_made`, called from `land_native`), since a landing is on the rehearsal rule as adds only and adopting rewrites a playlist that existed. The refusal names the route: land without `--jobs`, then `inbox split`.

**Measured cost.** Two commands where one would do, at a sitting that made the playlist by hand first. Nothing is doubled or lost.

**Closes when:** the landing classifies an adoption as a change, so its gate asks a rehearsal, and adopts in the same commit. Ledger only.
