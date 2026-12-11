---
title: The set backfill's nothing missing gate freezes a write set its thaw rejects, so its stale refusal names nothing
found: at the review of #1489, R-2638, 2026-12-11, on main's code as well.
issue: no
---

**The mechanism.** `_export_set_backfill` in `src/cratekit/export/set_cli.py`
holds the nothing missing gate's identity, `{"kind": "export-set-backfill",
"names": []}`, on the run so "a stale refusal here names the sets a broken
apply left behind". `set_frozen._write_set` accepts only a write set of the
shape the planned branch writes, so `thawed` returns None for the whole record
and the next continue has nothing to name against.

**Measured cost.** Driven at round two of the review: a backfill whose only
recorded empty set could not be read at the gate (nothing missing), then read
at the continue, refused DECISION_STALE as it should, with no `changed since
it was shown` line. Nothing written wrongly; the screen names less than its
comment says.

**Closes when:** the nothing missing gate holds a write set `thawed` accepts
(a `sets` list, empty), and a test drives that continue and reads the line.
Ledger only: a screen that names less.
