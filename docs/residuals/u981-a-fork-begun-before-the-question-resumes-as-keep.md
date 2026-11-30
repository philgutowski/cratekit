---
title: A fork begun before U981 resumes as keep, whatever its drive was meant to be called
found: at the build of #1117, U981, 2026-11-30.
issue: no
---

**The mechanism.** A fork record written by U975 carries no `drive` block, so
`resumed_drive_name` reads it as `keep` and the drive's current name, never
asking, since a rename part way would move a mount the paths already written
name.

**Measured cost.** None known: no fork has run live (A245, #1108, is the
first). A person who wanted another name renames the drive after the fork
finishes and runs setup, which offers the prefix rule.

**Closes when:** A245 runs on U981's code. Ledger only.
