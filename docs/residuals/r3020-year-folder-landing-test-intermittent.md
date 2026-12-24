---
title: The test of a rehearsed landing refused to the app after its twin failed once in a full battery and passes alone
found: at the final battery of R-3020, #1836, 2026-12-24.
issue: no
---

**The mechanism.** Not known. `tests/test_u1172_year_folder_once.py::test_a_rehearsed_landing_after_the_twin_is_refused_to_the_app_until_rehearsed_again`
was the one newly failing test of `cloud_battery.py compare` at `e2f94a541`, the branch with
`main` at `afb587afd` merged in. It passed alone, with its file under `-n 4`, and 32 times
over eight processes at once on four cores. It runs no `sync pair`, which is all R-3020
changed, and `main` had just brought in R-3015's change to
`src/cratekit/intake/rehearsal_scoped.py`, which a rehearsal's verdict is read through, so that
is the first place to look; nothing shows it is the cause.

**Measured cost.** One battery run again. `compare` keeps no traceback of a newly failing test,
so the run that failed cannot say why.

**Closes when:** a failing run's output is kept and the cause it names is fixed. Ledger only
until it is seen again: one failure, no user facing effect shown.
