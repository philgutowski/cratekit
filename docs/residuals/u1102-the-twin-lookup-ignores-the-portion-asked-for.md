---
title: crate backup run --only reports an open job for the other portion as the backup asked for
found: at the review of #1463, U1102, 2026-12-10.
issue: no
---

**The mechanism.** `_open_twin` in `src/cratekit/backup/cli.py` compares the
verb, the library, the rehearsal flag and the destinations, not `--only`. Asking
`--only files` while a `--only database` job is open returns the database job
with `backup-already-queued`, and no files job is filed.

**Measured cost.** Driven at the review from the terminal. The menu bar app runs
its portions one after the other, so it cannot reach it. A person is shown a
job that backs up the other portion, and the warning does not say so; resuming
it and asking again backs up what was asked.

**Closes when:** the twin rule says the portion differs, or treats jobs for two
different portions as not twins. Ledger only: a wording and a terminal path.
