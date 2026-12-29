---
title: A night pass stopped by a call Tidal never answered is not continued by the next firing
found: at the review of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** `CONTINUES` in `cli/sync_night.py` lists the stops waiting mends, and `provider-no-answer` is not in it. It cannot simply join, since the same reason stands for a change that may have been made, which a pass continued without a look could send again.

**Measured cost.** Driven on fakes: the record holds no pass to continue, where a cooldown's does, and the next firing begins a new one. What was landed stays landed.

**Closes when:** a silence that asked for no change is continued and one that did is not. Ledger only.
