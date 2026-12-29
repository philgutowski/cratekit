---
title: After a recovery that put no database down the playlist pairs still name the lost drive, and sync pair refuses them
found: at the review of #2067, R-3307, 2026-12-29.
issue: no
---

**The mechanism.** Where rekordbox's database was never on the lost volume, `restore bare-metal` recovers the mirror alone and lets go of nothing, since no older database arrived. The pairs record it laid down names the lost drive's volume, and once `crate setup` records the new one a sync refuses the record as another library's, `sync-pair-store-unusable`. R-3307 has the record name the new drive only where a database landed.

**Measured cost.** Driven in the review: the report says nothing of it, and after setup the sync refuses with "recorded against library". Nothing leaves the account: the pairs sync again once `library_id` in the record is the new drive's identity, which the refusal does not say in words.

**Closes when:** a recovery has the record name the new drive in this layout too, keeping what each pair remembers. Ledger only: the live proof of the recovery was dropped, and this layout's database is alive. R-522 and R-2174 read `library_id` too, of a job and of an account binding, and are other defects.
