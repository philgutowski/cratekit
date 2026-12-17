---
title: The bytes a backup says it sent count what rclone moved on the remote
found: at the build of #1544, U1127, 2026-12-17.
issue: no
---

**The mechanism.** `comparison_report` reads `sent_bytes` off rclone's `bytes` total, and doctor's backup age line and the menu bar app say it as what the run sent (U1102). On rclone 1.60.1 driving a local folder remote, that total also counts every file rclone moved server side: the old copy of a changed file going into the dated archive, a removed file archived, a rename under `--track-renames`. A 5 KB file replaced read as 10 KB sent.

**Measured cost.** Driven on rclone 1.60.1 against a local remote only. On the Mac's rclone and Google Drive it is unmeasured: later rclone versions count server side moves apart, and whether the total there is inflated is not known. Where it is, the line overstates an upload by the size of what was archived, up to double for a run of rewrites. U1127's `uploaded_bytes`, the walk's own sizes of the files logged as copied, does not depend on it.

**Closes when:** a sitting reads one files backup's `comparison.sent_bytes` against its `measures.uploaded_bytes`; if they differ, the line and the app say `uploaded_bytes` where it was read. Ledger only until that reading: the producer on the live setup was not driven.
