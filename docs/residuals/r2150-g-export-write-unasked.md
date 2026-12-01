---
title: The export asks whether its drive is away at the check only, and its write and the guard's place are unpinned
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** `export collection` asks `config.refuse_unless_mounted` in `_refuse_destination`, before the database is copied. `_make_folders` and `_write_new` ask nothing, so a drive that leaves inside the read window has the export and its folders made under the absent slot. Moved below `_refuse_unwritable_folder`, the guard kills nothing in its test file, since the test's mount folder is writable, and a root owned mount folder then answers `path-permission-denied` again. `_refuse_destination`'s docstring does not name the drive refusal.

**Measured cost.** Simulated by unmounting inside `_read`: exit 0, the export made under the absent slot. The eject inside the read window was not driven on a real drive. The reorder was a mutation and has no user cost today.

**Closes when:** `_make_folders` asks too, and a test with the mount folder unwritable pins the guard ahead of the folder check. Ledger only.
