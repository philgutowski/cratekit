---
title: A failed account question escapes the opener as a raw exception
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** `account_binding.ask_account` asks the sessions endpoint
for a client whose login did not name the account. A transport failure of that
call is not translated, so it leaves `account.resolve` as itself, and the
refused open holds nothing, so each attempt logs in again.

**Measured cost.** Driven at the review with a fake whose question raised: a raw
`ConnectionError` and 2 logins for 2 attempts. tidalapi 0.8.11's login sets
`user` from the sessions answer, so the real client never asks; not driven
against it.

**Closes when:** the question's failure is translated as a failed login is,
with a test. Ledger only.
