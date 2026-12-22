---
title: A resort reads the backup ages before the tree's derivation, not at its commit
found: at the review of #1692, U1177, 2026-12-22, round two.
issue: no
---

**The mechanism.** `rebuild_governed_tree` reads the ages once, after opening
the database and before deriving the tree; the recovery gates inside the engine
do not read them again. A live tree whose backups turn five days old while its
derivation runs still writes.

**Measured cost.** Not driven: the window is one tree's derivation time, not
measured on a real library. Backups at five days and a few seconds, against a
rule of five days.

**Closes when:** the ages are read again at the engine's commit gate for a
non rebuild workflow, or the window is measured and named as accepted. Ledger
only.
