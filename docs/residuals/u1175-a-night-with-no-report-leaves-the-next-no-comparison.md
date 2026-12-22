---
title: A nightly macOS run that reads no junit report leaves the next night with no comparison
found: at U1175's dispatched runs on the branch, 2026-12-22.
issue: no
---

**The mechanism.** `scripts/macos_battery_summary.py` writes a record that says the report was unread when the suite left no junit report, and the workflow saves it as that run's entry. The next run restores that entry, the newest under the prefix, and reads it as no comparison, though an older record with ids may still be in the cache. Run 51077921313 restored the entry of the diagnostic run 51076435810, which stopped before the suite, and said no earlier run's ids were found.

**Measured cost.** One night's line says nothing is compared where it could have compared against the night before that. It never reads as nothing new.

**Closes when:** a run with no report saves no entry, or the restore walks back to the newest entry holding ids. Ledger only.
