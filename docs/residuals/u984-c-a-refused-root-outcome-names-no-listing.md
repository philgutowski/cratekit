---
title: A files portion refused as an unproven root ran two destination listings and its outcome names none
found: at the review of #1123, U984, 2026-11-30.
issue: no
---

**The mechanism.** `_plan_files` lists the mirror and the archive root through `reading` before the root is proved, but a refusal by `_unproven` returns a plan with `destinations=()` and `read=()`, so the outcome carries `commands=()`. The comment at the listing says the outcome names every command rclone ran.

**Measured cost.** Driven with a counting runner: `list-destination` ran twice and the outcome of a `library-root-unproven` refusal reports no command. A job's outcome omits two read only listings; nothing is sent or changed.

**Closes when:** the refusal carries what was read, or the comment is narrowed. Ledger only.
