---
title: An own provider session copy outlives a delete of the shared item and a crate login, and nothing removes it
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** `secrets.delete` removes the shared item and its index entry only, and a `crate login` changes the shared value, which makes every own copy stale but leaves it in the keychain with the session it held, refresh token included. `secrets.get` never answers a stale copy or one with no shared item, so it is never read.

**Measured cost.** Driven on the Security double: after a delete the own item still held its session and `get` raised `CredentialMissing`. No verb in `src` calls `secrets.delete`; the copies are removed in Keychain Access only.

**Closes when:** a delete, and a login at a terminal, remove this Python's own copy, or a sitting decides the stale copies may stay. Ledger only.
