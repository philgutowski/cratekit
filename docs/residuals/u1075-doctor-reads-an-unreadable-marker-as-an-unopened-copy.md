---
title: Doctor reads a playlist row whose removal marker cannot be read as a copy that could not be opened, and sends the person to run doctor
found: at the review of #1385, U1075, 2026-12-07.
issue: no
---

**The mechanism.** `cli/doctor_library.py` turns every `CratekitError` the copy survey raises into `_copy_unopened`, which says "a copy of the database could not be opened" and passes on the cause's remedy. When one playlist row's `rb_local_deleted` is NULL, the keep folder survey (U1075) raises `soft-delete-marker-unreadable`, whose remedy is `run-doctor`, so `library.keep_folders_found` FAILs saying the copy would not open, though it opened and one row's marker could not be read, and tells a person reading doctor to run doctor. `library.playlist_numbers` (U958) sends every refusal of its survey through the same `_copy_unopened`; whether its survey raises on this row was not driven.

**Measured cost.** Driven at the review on a fixture database with WIP's marker set to NULL: FAIL, reason `soft-delete-marker-unreadable`, remedy `run-doctor`, detail "a copy of the database could not be opened". The status is right, since the plans refuse on the same row; the words and the act are wrong. Whether rekordbox ever stores a NULL marker on a playlist row was not driven; R-2525 covers the planners refusing on it.

**Closes when:** `_copy_unopened` tells an open that failed from a read that refused after it, and a refusal whose remedy is `run-doctor` is shown inside doctor with the act the cause's steps name. Ledger only: a wording fix behind a FAIL that is already right.
