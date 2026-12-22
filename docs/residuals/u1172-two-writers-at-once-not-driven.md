---
title: Two processes answering a landing's gate and its owned twin's gate at the same moment are not driven
found: at the review of #1687, U1172, 2026-12-22.
issue: no
---

**The mechanism.** U1172 drives the two gates answered one after the other, in both orders. The second always refuses stale, so one `Custom Playlists <year>` is made. Reading `twins.write` and the landing's write, each rechecks the folder (`twins.recheck`, `twins.recheck_landing`, `_refind`) inside its own guarded transaction before it commits. Two commits racing between one write's recheck and its commit were not driven.

**Measured cost.** Not driven, so neither reachability nor cost is measured. The app answers one gate at a time, and the pass runs one verb at a time.

**Closes when:** a test drives both writes from two processes, each held between its recheck and its commit, and reads one folder. Or a lock shared by the two writers is shown to serialize them. Ledger only.
