---
title: The streamrip adapter's provider calls are not counted in the gate
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The streamrip adapter asks `provider_gate.Gate.assert_open`
before it opens anything, so a cooling gate parks it, but its calls go out
through streamrip's own aiohttp session, which the gate cannot attach to as
it does the vendored client's requests session. The sessions ask, the login
and each track's metadata, stream lookup and download are neither counted
nor paced by the gate.

**Measured cost.** Driven at the review of #1143 through `acquire.cli.handle`:
five provider calls a track, none counted, so the hour's count is short by
that much and a rate limit answer met inside streamrip never trips the gate.
Reached only when a user chooses `acquisition.adapter = "streamrip"`.

**Closes when:** the adapter counts each call, by wrapping the client's
aiohttp session or its request methods, and reads a 429 or 403 into the gate.
Ledger only while the adapter is the recovery path.
