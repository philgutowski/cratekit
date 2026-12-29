---
title: A change to Tidal that was never sent can be said as one that may have been made
found: at the review of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** The HTTP library names silence while a secure connection is being agreed, or while a proxy opens one, a read timeout, the same as silence after the request went, so `_silence` in `core/provider_gate.py` calls the change not known. And a create that never connected keeps "no connection was made" from the gate while the outbound client, which cannot tell why a call sent once failed, adds that it may have been done all the same.

**Measured cost.** Driven on a listener that takes a connection and says nothing: the person looks at Tidal for a change that is not there. The words err on the safe side, so nothing is sent twice.

**Closes when:** the two are told apart by whether the request's first byte went. Ledger only.
