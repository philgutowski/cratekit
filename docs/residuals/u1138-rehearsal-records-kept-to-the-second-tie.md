---
title: Rehearsal records are timed to the second, so the newest of two kept in one second is not told apart
found: at the build of #1563, U1138, 2026-12-17.
issue: no
---

**The mechanism.** `rehearsal.record` writes `at` to the second, and
`rehearsal.latest` takes the maximum `at`, so of two rehearsals of one key kept
in the same second either may be read as the newest. U1138's verdict reads
every record of its scope and takes an equal one of this digest and today's
write code first, so the three visit verbs are not affected; the landing's
`land_cli.rehearsal_verdict` still reads `latest` by its folder and batch key.

**Measured cost.** Driven for `route resort` before the fix: a second
rehearsal in the same second read as differing and refused the apply. Not
driven for the landing, whose rehearsals take seconds each; a person would be
refused and rehearse again, never shown a write that was not rehearsed.

**Closes when:** `at` keeps microseconds, or `latest` breaks a tie by the
record file's modification time. Ledger only.
