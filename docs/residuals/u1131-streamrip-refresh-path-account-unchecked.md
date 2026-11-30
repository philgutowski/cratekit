---
title: On streamrip's refresh path the account it carries is the configured one, never the provider's answer
found: at the build of #1131, R-2141, 2026-11-30.
issue: no
---

**The mechanism.** streamrip 2.1.0's `TidalClient.login` checks the sessions
answer's `userId` against the configured `user_id` only when the stored token
has more than a day to run. Within a day of expiry it refreshes the token
instead and leaves `config.user_id` as the configuration file said, so the
account `account_binding.streamrip_account_of` reads is the one Cratekit's
materialised session file names, not one the provider confirmed. A session
file whose `user_id` and token disagree would pass the binding on that path.

**Measured cost.** Not driven. The file is written by Cratekit from its own
credential store, so a mismatch needs a person to have edited it; no run was
seen to take that path.

**Closes when:** the adapter asks the provider once on the refresh path, as
`ask_account` does for the vendored session, or refuses a login that took it.
Ledger only.
