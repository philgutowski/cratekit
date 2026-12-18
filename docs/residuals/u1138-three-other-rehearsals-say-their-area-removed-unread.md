---
title: The shared rehearsal engine, the landing and the swipe apply say their area was removed without reading it
found: at the review of #1563, U1138, round two, 2026-12-17.
issue: no
---

**The mechanism.** `rehearsal.remove` is `shutil.rmtree(..., ignore_errors=True)`.
`rehearsal_verbs.rehearse` (behind `sync pair`, `inbox rotate` and the other
verbs on the rule), `land_cli`'s native rehearsal and `swipe/apply.py`'s
rehearsal each record `"area removed": True` straight after it, unread. U1138
reads it for its three verbs (`rehearsal_scoped._removed`) and names where an
area was left; these three still do not.

**Measured cost.** Found by reading, not driven: a removal that fails on the
library volume leaves an area on disk that the screen calls removed, and the
next backup mirrors it until a person finds it.

**Closes when:** the three read `area_removed` after the removal, as
`rehearsal_scoped` does, and say where an area was left. Ledger only.
