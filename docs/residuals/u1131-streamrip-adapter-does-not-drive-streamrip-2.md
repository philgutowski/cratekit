---
title: The streamrip adapter does not drive the streamrip 2 client, so it fails before any login
found: at the build of #1131, R-2141, 2026-11-30.
issue: no
---

**The mechanism.** `streamrip._StreamripSource.authenticate` resolves a
`Client` or `client` attribute on the `streamrip` module and calls it with
`config_path=`, then calls `login()` synchronously. streamrip 2.1.0, read from
its wheel in a scratch directory and never installed, has neither shape: its
clients are `streamrip.client.TidalClient` and siblings, built from a
`streamrip.Config` object, and `login` is a coroutine. The module attribute
`client` is the subpackage, so calling it raises and the adapter reports
`AdapterAuthFailed`; a client built some other way would hand back an
unawaited coroutine, which leaves `logged_in` false, and the account read of
R-2141's fix then refuses it as a session that does not say whose it is.

**Measured cost.** Not driven against the real tool. The recovery adapter
AE9 names cannot download through streamrip 2 at all; the vendored adapter is
unaffected.

**Closes when:** the adapter builds the provider client from a
`streamrip.Config` and drives its coroutines, proven against the package's own
classes with a stand in for the network. Ledger only: the adapter is the
recovery path, not the one in use.
