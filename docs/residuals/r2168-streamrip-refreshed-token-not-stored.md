---
title: A token streamrip refreshes is not stored, so each run near expiry refreshes again
found: at the build of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The streamrip adapter builds its client's configuration in
memory from the materialised session file. streamrip 2.1.0's refresh path
writes the new access token and expiry into that configuration only, and the
adapter never writes them back into the file, so `materialised_session`'s
write back finds the file unchanged and the keychain keeps the old token.

**Measured cost.** Read, not measured live: every run within a day of the
stored expiry refreshes again, one extra call to the provider's token
endpoint per run, and once the stored access token expires every run is
refused by the account ask (its own residual) until the user signs in again.
Writing the refresh back adds a path that writes, which the card kept out of
its scope.

**Closes when:** the adapter writes a refreshed token back into the session
file in the stored session's shape, so the existing write back stores it.
Ledger only.
