---
title: A backup driver killed outright leaves a running job that holds every later backup the app starts, and the quit apply
found: at the review of #1463, U1102, 2026-12-10.
issue: no
---

**The mechanism.** A backup job whose driver dies by SIGKILL (power loss, a
forced restart, a crash) stays `running` in the queue, and `crate status`'s
glance lists it in `jobs_running` because the glance does not reconcile a dead
driver. `crate backup run --only database` then reports that job as already
queued, the app's `BackupAvailability` reads `Backing up...`, and `SwipeWatch`
holds the quit apply behind the job. SIGTERM to the process group ends the job
`cancelled`, so only an outright kill produces it.

**Measured cost.** Driven at the review: the job forked, killed mid copy, the
glance and both `--only` asks read as above. The app's own backups and the quit
apply wait until a person runs `crate job resume` or `crate job cancel` in the
terminal. Pre-existing for Back up now; U1102 makes the producer more frequent
by starting backups with nobody at the Mac.

**Closes when:** the glance reconciles a running job whose driver is gone, as
`crate backup run --job` already does. Ledger only: it closes at a terminal
with one command and nothing is lost.
