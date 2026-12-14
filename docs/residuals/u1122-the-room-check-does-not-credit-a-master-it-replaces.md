---
title: crate master's room check does not credit the master an overwrite replaces
found: at the build of #1536, U1122, 2026-12-14.
issue: no
---

**The mechanism.** `mastering.check_room` counts the master's estimated size
against the destination's free space, but under `--overwrite` the existing
master at the same path is replaced, so its bytes come back. A destination
with room for one master but not two refuses `destination-too-small` on a
rerun with `--overwrite`.

**Measured cost.** Not driven. The refusal is the conservative error, before
any work, and names `--output-dir`; moving the old master aside works too.

**Closes when:** the check subtracts the size of a file it will replace.
Ledger only.
