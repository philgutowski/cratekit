---
title: A streamrip client with no logged_in attribute at all is untested by the account read
found: at the review of #1131, R-2141, 2026-11-30.
issue: no
---

**The mechanism.** `account_binding.streamrip_account_of` reads the account
only when `logged_in is True`. A mutation that reads a missing `logged_in` as
logged in (`getattr(client, "logged_in", True)`) kills no test, since no stand
in carries `config.user_id` without the attribute.

**Measured cost.** None reachable: both streamrip releases read, 2.1.0 and
1.9.7, declare `logged_in` on their base client.

**Closes when:** a test hands a client with `config.user_id` and no
`logged_in` and sees it refused. Ledger only.
