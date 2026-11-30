---
title: On streamrip's refresh path the account it carries is the configured one, never the provider's answer
found: at the build of #1131, R-2141, 2026-11-30.
issue: no
---

**The mechanism.** streamrip 2.1.0's `TidalClient.login` checks the sessions
answer's `userId` against the configured `user_id` only when the stored token
has more than a day to run. Within a day of expiry it refreshes the token
instead and leaves `config.user_id` as configured, so the account
`account_binding.streamrip_account_of` reads is one the provider never
confirmed. A configured id that disagrees with the token's account passes a
library bound to the configured id, and binds an unbound library to it.

**Measured cost.** Driven at the review of #1131 on a transcription of
2.1.0's login: configured 111, a token of account 222, one hour to expiry,
`authenticate` passed on a library bound to 111 and bound an unbound library
to 111; with six days to expiry both were refused. Not reachable today: the
one candidate producer, the session file Cratekit materialises, names no
`user_id` at all, and the adapter cannot drive streamrip 2 (its own residual).
No test pins the refresh path either way.

**Closes when:** the adapter that drives streamrip 2 asks the provider once on
the refresh path, as `ask_account` does for the vendored session, or refuses
a login that took it. Ledger only while unreachable.
