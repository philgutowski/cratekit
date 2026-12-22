---
title: A set playlist deleted from the account by hand makes every sync pass warn about it for good
found: at the build of #1734, U1202, 2026-12-22.
issue: no
---

**The mechanism.** The set step reads each recorded set's playlist to compare
it with the library. One a person deleted from the account, never archived,
is still in the outbound ledger, so its listing refuses, the step waits with
that refusal, and the pass's `sync.land.sets` row is a warning each time.
Nothing here tells a playlist deleted from one that could not be read, so the
conservative reading waits, and no verb forgets a set's record.

**Measured cost.** One warn row a pass and one refused listing, not driven on
the live account. Nothing is written.

**Closes when:** the ledger can record that a set's playlist is gone from the
account, or the account answers absent apart from unreadable. Ledger only.
