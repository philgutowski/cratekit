---
title: Three service tests prove less than their names say
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `test_the_service_touches_no_rekordbox_and_no_outside_service` reads the imports of three files, while the database is reached through `deal_cli`, held by U986's own test. `test_phones_lists_and_revokes` asserts `"revoked_at=2" in` the terminal listing, which a label carrying that text would also pass. No test drives a second live service on the port.

**Measured cost.** None: the reviewer drove 39 requests across every route with the live database's bytes unchanged, `answers.db` the only file changed, no temporary copy left, and an audit hook saw no connect, lookup or process start.

**Closes when:** each test asserts what its name says. Ledger only.
