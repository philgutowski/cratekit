---
title: A snapshot prune that fails part way reports nothing of what it had already deleted
found: at the review of #1462, U1101, 2026-12-10.
issue: no
---

**The mechanism.** `restore_retention.prune` deletes the plan's captures one `shutil.rmtree` at a time and raises on the first that fails. `crate restore prune` lets that raise reach the command line, so a run that deleted three captures and failed on the fourth ends `internal-error` with empty data, and `rmtree` can leave the failing capture half deleted. If the half deleted capture has lost its `.db`, retention no longer lists it, so doctor's `restore.snapshots` no longer counts it.

**Measured cost.** Driven by review round one: an `EIO` on the second `rmtree` gave `internal-error`, `report-defect` and `data {}`, with the first capture already gone. The report says nothing false, only less than happened. The half deleted folder is read from the code, not driven.

**Closes when:** `prune` returns what it removed alongside the failure (or renames each capture aside before deleting it), and the verb reports both. Ledger only: no row or file is lost that the prune was not asked to delete.
