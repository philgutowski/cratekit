---
title: An adds only landing into a gapped playlist renumbers rows already there, unrehearsed and counted as no change
found: at the review of #1429, U1090, 2026-12-09.
issue: yes
---

**The mechanism.** `commit_guarded` runs the adds only check
(`rb_adds_only.assert_adds_only`) before `close_gaps`, which renumbers the
`TrackNo` of every membership in a playlist the commit touched so it reads 1
to N (U958). When a landing adds to a playlist that already holds a gap (an
INBOX playlist or Analyze, after a removal made before U958 or a hand removal
in rekordbox), the gap closing rewrites positions of rows that existed before
the run. `land_native.classify` cannot see the gap, so the gate reads
`adds only, not rehearsed` and 0 changes, and the backstop, which ran first,
does not refuse it.

**Measured cost.** Driven by the round one review on a disposable copy: a gap
made with SQL in Analyze, then an adds only landing applied with no rehearsal;
both existing memberships' `TrackNo` moved (1 to 0 on the marked row, 2 to 1
on the live one). Order is kept, and `gap_violations` proves the result from
SQL, so no row or order was lost; the cost is a gate that says no change while
existing positions are rewritten unrehearsed. The real producers (45 of 737
live playlists were gapped on 2026-11-24) cannot be driven in a container.

**Closes when:** the classifier counts the planned gap closing in each
playlist the landing adds to as changes (read from SQL with the plan, so the
rule requires a rehearsal), or the gap closing is declared order preserving
and exempt in the rule, CLAUDE.md and the gate's words. It earns an issue as a
write to existing rows the product reports as none (METHOD's board bar, b).
