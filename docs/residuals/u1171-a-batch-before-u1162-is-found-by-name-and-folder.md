---
title: inbox split finds a batch no landing record ties to its playlist only by a date first name and its folder
found: at the review of #1664, U1171, 2026-12-22.
issue: no
---

**The mechanism.** `split.batch_playlist` finds a batch through a committed landing record that names its batch playlist and its folder. Failing that, it takes the one live playlist directly under INBOX of the date first name typed that no record names an account or set playlist, and only while the batch folder of that name is under the music folder (`rotate.batch_folder_there`), as rotate and `playlist redate` prove a batch. A landing between U111 and U164 recorded its batch playlist but not its folder, and the filing after a landing moves the folder away, so such a batch refuses `inbox-split-batch-unfound`; and a playlist made by hand named exactly as a batch folder still on the volume would be taken as that batch.

**Measured cost.** The first was driven by rewriting a landing's record: the split refuses, nothing is written. Such batches have most likely rotated already. The second needs a person to name a playlist exactly as a dated folder; not driven.

**Closes when:** every landing that made a batch is read by its record, its folder recorded or read from its filing record. Ledger only.
