---
title: A row held out with tag rows --leave on every run is never recorded, so the first run without it writes over a hand change
found: at the review of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** `tag rows` records the rows its plan saw agreeing or left, but never a row `--leave` holds (`tagging/rows.py` `plan_rows`), so a held row keeps whatever baseline it had. A row held out since before U1026 has none, and the first run without `--leave` reads it unjudged and writes it from its file, named in the not judged count.

**Measured cost.** Driven at the review: after two runs holding row 10, the first run without the flag planned a write, counted as not judged. A row held out after a run that read it keeps its baseline and is kept as a hand row.

**Closes when:** a held row that agrees with nothing is recorded as seen, or `--leave` is retired now that a hand change is kept without it. Ledger only: the plan names the row as not judged.
