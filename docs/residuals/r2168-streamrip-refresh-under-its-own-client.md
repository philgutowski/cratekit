---
title: streamrip refreshes a PKCE session's token under its own client id
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The stored session is a PKCE one. Within a day of its
expiry streamrip 2.1.0's login posts its refresh token with the client id and
secret embedded in streamrip, not the client that minted it.

**Measured cost.** Unmeasured: if the provider refuses that, every run within
a day of expiry ends `auth-failed` with `reauthenticate-provider`, and a new
sign in mints another PKCE session with the same life. The first thing for
an attended sitting that chooses the streamrip adapter to read.

**Closes when:** a refresh under streamrip is seen to work on a real session,
or the adapter refreshes through the client that minted the session.
Ledger only.
