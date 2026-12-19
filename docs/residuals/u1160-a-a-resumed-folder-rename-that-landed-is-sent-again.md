---
title: A resumed mirror folder rename that already landed on the account is planned and sent again
found: at the review of #1632, U1160, 2026-12-19.
issue: no
---

**The mechanism.** `mirror.plan` plans a folder rename whenever the ledger record carries an `account_name`, without reading whether the account root already lists the folder under rekordbox's name. An apply stopped after `rename_folder` landed but before `ledger.renamed_mirror` dropped the carried name (the hour's line between the two) leaves a record whose resume plans "rename the root folder 'A' to 'B'" over a folder the account already calls `B`, and sends the rename once more.

**Measured cost.** Driven on the fake at the review: the resume converges, one extra write, and a gate line that names a rename already made. A provider that refused a rename to the name a folder already has was not measured; the attended verification would see it.

**Closes when:** the plan reads `root[folder_id]` and, where it already equals rekordbox's name, plans the ledger's drop alone. Ledger only.
