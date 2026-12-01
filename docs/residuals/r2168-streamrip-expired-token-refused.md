---
title: An expired stored token is refused by the streamrip adapter's account ask rather than refreshed
found: at the build of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The adapter asks the provider's sessions endpoint whose the
stored access token is before streamrip's login, as the card's approach says.
A token already past its expiry is refused by that endpoint, so the run ends
`auth-failed` with `reauthenticate-provider`, though streamrip's own refresh
path, with a valid refresh token, would have opened it.

**Measured cost.** Not reachable on a stand in; read from the order. A user
who leaves the streamrip adapter unused for longer than the token lives must
sign in again, where refreshing first and then asking would not. Together
with the token not being stored after a refresh, a run within a day of
expiry works and one after it does not.

**Closes when:** the adapter refreshes an expired token first and asks the
sessions endpoint with the refreshed one, or the stored token is kept fresh.
Ledger only.
