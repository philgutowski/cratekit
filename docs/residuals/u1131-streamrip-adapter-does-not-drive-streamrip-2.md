---
title: The streamrip adapter does not drive the streamrip 2 client, so it fails before any login
found: at the build of #1131, R-2141, 2026-11-30.
issue: yes
---

**The mechanism.** `streamrip._StreamripSource.authenticate` resolves a
`Client` or `client` attribute on the `streamrip` module and calls it with
`config_path=`, then calls `login()` synchronously. Neither streamrip 2.1.0
nor 1.9.7, read from their wheels and never installed, exposes that entry
point. In 2.1.0 the clients are `streamrip.client.TidalClient` and siblings,
built from a `streamrip.Config`, and `login` is a coroutine; the module
attribute `client` is the subpackage, bound because `media/track.py` imports
it, so calling it raises. A client built some other way would hand back an
unawaited coroutine, leaving `logged_in` false, and R-2141's account read
refuses it as a session that does not say whose it is.

A working driver still has no account id to hand the client: the session file
Cratekit materialises for this adapter holds `access_token`, `expiry_time`,
`is_pkce`, `refresh_token` and `token_type`, and no `user_id`, so 2.1.0's
login would refuse it on the sessions path (`User id mismatch`) and leave it
empty on the refresh path.

**Measured cost.** Driven at the review of #1131 with a stand in module bound
to 2.1.0's top level names: every run through the streamrip adapter, bound or
unbound, ends `auth-failed` with `reauthenticate-provider` and the detail
`'module' object is not callable`, on `main` before and after #1131. The
recovery adapter AE9 names is unusable, and the remedy it names is false,
since signing in again cannot fix it. R-2141 earned #1131 for the same cost.

**Closes when:** the adapter builds the provider client from a
`streamrip.Config`, drives its coroutines, and supplies a `user_id` the
provider confirmed (never the binding record, which would make the check
circular), proven against the package's own classes with a stand in for the
network.
