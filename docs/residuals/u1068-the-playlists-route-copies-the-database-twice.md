---
title: The playlists route now copies the database twice and reads every answer on each opening of the source sheet
found: at the review of #1362, U1068, 2026-12-03.
issue: no
---

**The mechanism.** `service._playlists` calls `deal_cli.tree` and `deal_cli.new_downloads`, each taking its own `rb_writer.read_only_copy`, and the second also reads the whole answer history to count.

**Measured cost.** Not measured: a fixture's size says nothing of the real library's. The cost is time before the source sheet shows its tree.

**Closes when:** the two read one copy, measured against the real library at a sitting. Ledger only.
