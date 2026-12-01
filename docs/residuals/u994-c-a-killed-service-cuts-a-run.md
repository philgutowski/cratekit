---
title: A swipe serve killed by SIGTERM or SIGHUP stops an unattended run wherever it is
found: at the review of #1158, U994, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/serve_cli.py` joins the runner when the service
stops on Ctrl-C, and the runner's thread is not a daemon, so a normal stop
lets a run under way finish. A SIGTERM or SIGHUP (a terminal window closed, a
launch agent stopped) has no handler and ends the process mid run.

**Measured cost.** Not driven. A run cut after rows left the collection is
finished by the next run, as a stopped `swipe apply` is (U991's finishing
path); a run cut inside the database write is the write handle's own
transaction.

**Closes when:** `swipe serve` turns SIGTERM and SIGHUP into the same stop as
Ctrl-C, or a test kills a run mid pass and the next run finishes it. Ledger
only.
