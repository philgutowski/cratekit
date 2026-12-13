---
title: A restore of a landing that made no playlist is counted with the landings whose tracks were removed, not as rolled back
found: at the review of #1524, U1121, 2026-12-12.
issue: no
---

**The mechanism.** `deletion.library.landed_absences` puts a landing whose
record names no playlist made, and whose every row is gone, under `unproven`.
The gate counts those landings as `landings with no playlist of their own,
files kept`. A clean `crate restore run` of such a landing leaves exactly that
signature, so it is counted there rather than as `landings read as rolled
back`, the line it took before the fix round.

**Measured cost.** Driven at round two: a restore of a landing that made no
playlist shows the new line and not the rolled back one. Its files are kept
either way, and the line is true (it made no playlist of its own). Only the
gate's grouping changed.

**Closes when:** the session record a `crate restore run` leaves is read to
tell a restored landing apart, and counted as rolled back. Ledger only.
