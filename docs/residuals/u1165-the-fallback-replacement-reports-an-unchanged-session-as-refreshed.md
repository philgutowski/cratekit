---
title: A fallback login whose session did not change, and whose own copy could not be replaced, warns that the refreshed session could not be stored
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** After the provider refuses this Python's own copy, `_login` signs in from the shared item and `write_back(replace_own=True)` saves even an unchanged session, so the refused copy is replaced. If that save fails, the login notes it and the verb warns "the provider session this run's login refreshed could not be stored", though nothing was refreshed; the streamrip scope, which passes no tolerance, would raise it.

**Measured cost.** Read from the source, not driven; it needs a provider refusal of the own copy (see the download residual) and a keychain refusal of the replacement at once.

**Closes when:** the replacement's failure is noted apart from a refresh's, or the fallback is shown never met. Ledger only.
