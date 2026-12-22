---
title: A battery run on a moved clock reads file ages and libfaketime's own errors as failures, so its year failures are the ones that fail at no other offset
date: 2026-12-22
category: workflow-issues
module: "tests, scripts/cloud_battery.py, src/cratekit/intake/batch_name.py, src/cratekit/sync/twins.py"
problem_type: workflow_issue
component: testing_framework
root_cause: missing_workflow_step
resolution_type: workflow_improvement
severity: medium
tags: [new-year, clock, libfaketime, battery, machine-bound, year-folder, batch-name]
symptoms:
  - "A whole battery with the wall clock moved eleven days reads two hundred new failures, nearly all unrelated to the year"
  - "OSError: [Errno 22] Invalid argument in tests that run a subprocess or a pipe, only under LD_PRELOAD"
---

**What happened.** U1172 had to show that every battery reads the same on 2027-01-01 as on 2026-12-31. It moved the wall clock with libfaketime and ran the whole base battery once. 213 ids failed beyond the base's own failures, and only two were the year's (R-2769).

**How to run it.** Nothing is installed. The container's apt lists are empty, so `apt-get download` finds nothing. Fetch the deb from the Ubuntu pool by hand and unpack it into scratch:

    curl -O http://archive.ubuntu.com/ubuntu/pool/universe/f/faketime/libfaketime_0.9.10-2.1_amd64.deb
    dpkg -x libfaketime_0.9.10-2.1_amd64.deb <scratch>/ft

Run the suite through `cloud_battery.measure_suite` with these set in the environment, so the plugin and the command are the baseline's:

- `LD_PRELOAD=<scratch>/ft/usr/lib/x86_64-linux-gnu/faketime/libfaketimeMT.so.1`
- `FAKETIME=+11d`, relative, so time still runs
- `FAKETIME_DONT_FAKE_MONOTONIC=1`, so timeouts hold
- `FAKETIME_DONT_RESET=1`

Run it in a worktree of the base with its own venv, so the branch can be edited meanwhile. Then rerun the new ids at the year offset and at three controls: no preload, the preload at `+0d`, and an offset that stays in the year (`+5d` from late December). At U1172, 147 of the 213 failed with the preload at `+0d`, the clock not moved at all. Pass the ids through Python's argument list, never the shell, since a parametrized id can hold a space.

**What it cannot see.** The wall clock moves and the times the kernel stamps on files do not. A file written a moment ago reads eleven days old, which fails every test of an age limit under the offset: the seven day frozen mirror plan, an export's freshness, and the remembered library read's rewrite window. Under the preload, a test that runs a subprocess, a pipe or a timed wait fails at random with `OSError: [Errno 22] Invalid argument`, at every offset. An id that fails at a control offset as well is the method's, but a year dependence underneath it is masked, and the record must say how many it masked. A test that reads the day once at import reads the moved day too, so a moved run cannot find that class (U1175's three files).

**What read the year.** Of the 213, the two year failures fail alone at `+11d` every time and pass at every control. The pytest plugin approach the card offered, moving `batch_name.calendar_today` and the other date seams, sees only the readers that go through a seam. libfaketime sees every reader, at the price above.
