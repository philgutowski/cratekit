---
title: Two behaviour scenarios still apply an adopt move and a sync removed with no rehearsal, so every behaviour capture exits 1
found: at the build of #1682, U1179, 2026-12-22, on the base `16c9af9b3` as well.
issue: no
---

**The mechanism.** U1178 made `adopt move` and `sync removed` refuse an
unrehearsed apply. `tests/behaviour/adopt.py::test_move_job_queued_driven_and_reported`
and `tests/behaviour/sync.py::test_collection_removal` still answer the gate
with no `--rehearse` before it. The scenario files are collected by
`scripts/behaviour_compare.py` alone, never by the suite, so U1178's battery
did not name them.

**Measured cost.** Both fail on the base. `behaviour_compare.py capture` exits
1 there, so a restructuring card has no base capture to compare with, and
`tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
sits in the Linux baseline as if the machine caused it.

**Closes when:** both scenarios rehearse under their run before the apply, and
that test passes on Linux.

**Beside.** R-1788, R-1942, R-2660 and R-2816 name the same test for its cost
or its intermittence; this is a refusal that fails it every time.
