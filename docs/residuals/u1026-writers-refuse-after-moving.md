---
title: Over an unreadable row baseline, swipe apply places a favourite and the native landing moves files before either refuses
found: at the review of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** Each writer of a row's genre or vocal tags asks `row_baseline.assert_readable` before its own session, but `swipe apply` runs its favourite step before its vocal and genre steps reach the check, and `intake land` moves the batch's files into the library before `native.apply_rows` asks. An unreadable baseline then refuses with `row-baseline-unreadable` after the favourite is placed, or with "no row was added" over files already moved, which stay.

**Measured cost.** Driven at the review with the baseline file made unreadable by hand: the favourite was placed and the run exited 30 on every sync until the file was fixed; the landing named the moved file. No producer of an unreadable baseline was driven, so reachability is unmeasured.

**Closes when:** `swipe apply` and `intake land` ask the baseline before their first write, with the other refusals they check at the start. Ledger only: nothing is lost, and the refusal names the file and the step.
