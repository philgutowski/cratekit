---
title: The guard on a day read at import misses a method alias and a time read through fromtimestamp
found: at the review of #1690, U1175, 2026-12-22.
issue: no
---

**The mechanism.** `tests/test_no_day_read_at_import.py` refuses a module level `date.today()`, `datetime.now()`, `datetime.today()` or `datetime.utcnow()` under any import alias. It returns nothing for `today = date.today` followed by `TODAY = today()`, for `date.fromtimestamp(time.time())`, or for `functools.partial(date.today)()`, each of which reads the day at import too.

**Measured cost.** None today: the review grepped `tests/` for module level `time.time`, `fromtimestamp` and `strftime` assignments, and for module or session scoped fixtures that read the day, and found none. The guard flags exactly the four base files the card fixed.

**Closes when:** the guard follows a name bound to one of those methods, and a call of `fromtimestamp` on `time.time()`, or a test shows none can appear. Ledger only.
