---
title: The provider client's warnings no longer reach the terminal, and only its errors are named on the envelope
found: at the review of #1554, U1130, 2026-12-17.
issue: no
---

**The mechanism.** U1130 gives the `tidalapi` logger one handler of Cratekit's with propagation off (`core/client_log.py`, installed in `cli.run`). It keeps records at error level or above, which the envelope names as `provider-client-log`; a warning is dropped. The client logs a few warnings that are not about a lookup, an expired refresh token among them (its `session.py`, near line 746), which used to reach the terminal through the last resort handler.

**Measured cost.** Not driven. Whether Cratekit's own cause for a session that cannot be refreshed says as much as the dropped warning did was not measured; the login path raises its own refusal when the session is unusable.

**Closes when:** a run that meets such a warning is driven against a fake that logs it and the envelope is read; if it says less than the warning did, warnings naming the session are kept too. Ledger only.
