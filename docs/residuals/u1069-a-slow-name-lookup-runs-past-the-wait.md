---
title: The night pass's connection check does not bound a name lookup, so an offline refusal can come a round past its two minutes
found: at the review of #1361, U1069, 2026-12-03.
issue: no
---

**The mechanism.** `preflight.connects` gives `socket.create_connection` a three second timeout, which bounds the connect but not the resolver's lookup before it. A round probes three hosts in turn, so a resolver that stalls after wake makes a round slower than the five second pause, and a round begun just before the deadline finishes after it.

**Measured cost.** Driven with a stand in `getaddrinfo` that sleeps two seconds and then fails: `connects` returned False after 2.0 s against a 0.5 s timeout. Time only: an offline firing holds no lock and opens no budget while it waits. A slow macOS resolver after a real wake was not driven.

**Closes when:** each round's lookups are bounded by a deadline of their own (a lookup on a worker thread joined with a timeout), or the guide names the bound as about two minutes plus one round. Ledger only: maintainer facing, no data, no false report.
