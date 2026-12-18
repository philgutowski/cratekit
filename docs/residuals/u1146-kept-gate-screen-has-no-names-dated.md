---
title: The gate screen kept from the evening does not say the day a waiting landing's names carry
found: at the review of #1595, U1146, 2026-12-18.
issue: no
---

**The mechanism.** U1146 adds the `names dated` line to `intake land`'s gate screen when the pass's day is not today, but the screen a person or the app reads before answering is the one kept on the run when the gate refused (`gates.py`, read by `run show` and `waiting()`), made on the evening, when the day was today. The line shows only on a fresh plan of the run or the pass the next morning.

**Measured cost.** Driven by the round one review: asked on the evening, the calendar turned, `run show RUN` holds no `names dated`. The names shown are true, so nobody is told anything false; only the note that they are yesterday's is missing.

**Closes when:** `run show` and the waiting read add the line when the run's arguments carry a pass whose day is not today. Ledger only.
