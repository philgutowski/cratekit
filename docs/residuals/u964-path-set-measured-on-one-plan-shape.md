---
title: The rehearsal path set is measured on one plan shape, and a batch folder path inside vox.rows and dyn.rows reads as a write
found: at the build and review of #1083, U964, 2026-12-01.
issue: no
---

**The mechanism.** `land_cli.REHEARSAL_PATH_FIELDS` is pinned by a rehearsal driven with the mapping off on the fixture library's plan: no set archive, no account playlists, no label filing. A scratch path in a field only those plans carry is not in the set. `vox.rows` and `dyn.rows` hold the batch folder path beside each row's reading in one field, so a plan whose batch folder alone is spelled differently reads `differs-in-writes`.

**Measured cost.** Conservative in both cases: the verdict reads a write, the app is refused and the session stops and reads the lines. Five candidates for a wrong `differs-in-paths` were driven at review (a renamed file, an extra file, a changed time, a respelled folder, a target with rows added) and none produced one.

**Closes when:** the membership test is driven over a set landing, an account pass and a label filing, and the readings in `vox.rows` and `dyn.rows` are compared apart from their path, or the conservative reading is accepted as the rule.
