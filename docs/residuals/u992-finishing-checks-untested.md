---
title: No test fails when a stopped pass's finishing rows are dropped from swipe apply's file check
found: at review round two of #1156, U992, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/apply_cli.py: swipe_apply` asks the deletion pass's check before the gate when a row is offered or a stopped one finishes, and `swipe/apply.py: apply` asks it again on the write handle when either holds. Dropping `finishing` from either condition breaks no test: a pass that only finishes stopped rows would then meet the check after the gate, or not before the files move. The gap was on `main` too, where the guard was `anything`, which then meant offered or finishing.

**Measured cost.** Not driven to a failure: `finish_removed` runs the deletion pass's own checks, so a file it cannot answer still stays and is said. The cost is a refusal later than the gate says.

**Closes when:** a test drives a finishing only pass with a file the check refuses. Ledger only.
