---
title: U977 reads the brief's "check run" as the dry run rehearsal, so a backup run with --check claims an unmarked destination like any backup
found: at the build of #1107, U977, 2026-11-30.
issue: no
---

**The mechanism.** The brief says the check run and the plan report the same
verdict as the real run and write no marker. `crate backup run --dry-run` is
the rehearsal and writes none (`run_backup` runs the claims only when
`dry_run` is false). `crate backup run --check` is a real full check that
transfers, so it claims an empty or recorded destination,
as any real backup does, before it sends. Both report the same verdict, read by the same
plan. The conservative reading was taken since a `--check` run already sends
and archives.

**Measured cost.** None driven: a person who reads "check" as the full check
sees a marker written by it, which is what the next ordinary backup would
write anyway.

**Closes when:** Phillip says which he meant; ledger only.
