---
title: A rebind passes with account work still queued, which then runs on the next account
found: at the review of #1106, U976, 2026-11-30.
issue: yes
---

**The mechanism.** `account_binding.held_state` reads the four documents the
brief names (pairs, marks, the outbound ledger, watermarks). A queued job
approved against the bound account, a favourites sweep or an export, is none of
them, so `crate account rebind` releases the library, and the queued job binds
the next login's account and runs on it.

**Measured cost.** Driven at the review: with a favourites sweep queued, the
rebind succeeded and the sweep bound account 2 and ran to done, writing on an
account nobody approved the work for.

**Closes when:** a rebind refuses while an open job that opens the account is
queued for the library, naming it, with a test.
