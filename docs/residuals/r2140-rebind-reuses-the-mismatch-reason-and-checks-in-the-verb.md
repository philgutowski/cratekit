---
title: The rebind's work check lives in the verb, and a retired job carries the session mismatch reason
found: at the build of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** Two conservative calls the build made. The brief put the
open work check in `account_binding.assert_unheld`; feature packages are at
`tests/test_import_rules.py`'s core names ceiling, which `jobs.read_jobs` and
`jobs.queue_path` would pass, so the check is in `cli/verbs/account.py`, and
`account_binding.unbind` called alone does not read the queue (its one caller is
the verb, which reruns whole on its answer). A retired job's cause reuses
`provider-account-mismatch` rather than a new reason in `core/cause.py`, which
sibling cards were editing; `docs/GUIDE.md` and `CONCEPTS.md` define that
reason as the session signed in as another account, whose remedy does not apply
to a retired job (the cause carries its own step). `OFF_ACCOUNT_JOBS` was
classified by each worker module's imports, so `acquire.bandcamp-fetch`,
`label.judge` and `tag.folder` count as account work without a drive showing
they open the account.

**Measured cost.** None to a person beyond a refusal that may name a job not
strictly account work, which the refusal names so it can be cancelled.

**Closes when:** the ceiling is raised by the coordinator's call and the check
moves into `assert_unheld`, a reason of its own is declared for a retired job,
and each worker's account use is measured.
