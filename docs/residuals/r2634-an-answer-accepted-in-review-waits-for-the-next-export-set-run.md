---
title: A candidate accepted in review between export set's gate and its continue joins only on the next run
found: at the review of #1486, R-2634, 2026-12-11.
issue: no
---

**The mechanism.** R-2633's shape one module over. Since R-2634 a continued
`export set` applies the rows its gate showed, frozen on the run, and reads no
review answer again (`src/cratekit/export/set_frozen.py`, `plan_from_wanted`
in `src/cratekit/export/set_cli.py`), so a candidate a person accepts in review
after the plan and before the continue is not on the playlist that continue
makes. A new `export set` run plans afresh and adds it.

**Measured cost.** Driven on fakes at the review: row five shown unmatched with
two exact hits, `tid-5b` accepted in review, then `run decide ... apply
--continue` wrote four tracks; a fresh run then added `tid-5b`. One more run
and gate, nothing wrong written, as the brief asks the continue to apply what
was shown.

**Closes when:** a continue reads the review store for the rows its gate showed
unmatched and offers what was accepted as a changed write set, or the row's
reason says the accepted answer is used by a new run rather than the next.
Ledger only: nothing is lost and the next run finishes the workflow.
