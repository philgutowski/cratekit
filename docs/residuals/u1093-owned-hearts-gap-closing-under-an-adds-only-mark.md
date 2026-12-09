---
title: The owned hearts alone, read as adds only, renumber rows already in a gapped All Favorites or month unrehearsed
found: at the review of #1439, U1093, 2026-12-09.
issue: no
---

**The mechanism.** U1093 puts the pass's owned hearts alone on the rehearsal
rule (`land_native.classify_owned`), so a plan of memberships alone goes to
its gate read `skipped` and is written on a handle marked adds only. The
placement's `add_memberships` touches All Favorites and the month, and
`commit_guarded` runs `close_gaps` after the adds only check, as R-2585
describes for the landing. When either playlist already holds a gap (a
membership a person removed in rekordbox, then hearted again), the existing
rows' `TrackNo` is renumbered with no rehearsal while the gate says 0 changes.

**Measured cost.** Driven by the round one review on a disposable copy: a gap
made by SQL (live rows at 1 and 5) and a removed then rehearted membership
each read `{"adds": 2, "changes": 0}` and `skipped`, and the existing rows
moved (5 to 2; 1 to 0 and 2 to 1). Order is kept and no row is lost; whether
rekordbox's own removal leaves such numbering is unmeasured, as for R-2585.

**Closes when:** R-2585's fix (#1441) covers `classify_owned` as it covers
`land_native.classify`, counting the gap closing in each playlist the plan
adds to as a change, or declaring it order preserving and exempt for both.
Ledger only: the same mechanism as R-2585, whose issue carries it.
