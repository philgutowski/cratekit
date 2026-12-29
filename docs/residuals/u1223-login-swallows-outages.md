---
title: The downloader's own login reads a provider that could not be reached as a session no longer valid
found: at the build of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** The downloader's login answers "no" over every failure. `_VendoredSource._authenticate` asks the gate first whether the call was parked or, since U1223, met silence; any other outage, a connection refused or reset or a name that does not resolve, still ends as "the stored provider session is no longer valid" and asks for a sign in.

**Measured cost.** Driven on a listener that refuses the connection: the person is told to sign in again while offline, which cannot work and is not needed. Nothing is lost.

**Closes when:** the login says an outage as one, whatever ended the call. Ledger only.
