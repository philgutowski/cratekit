---
title: A deal is recorded before its reply is built, so a failure after the commit holds the dealt tracks back
found: at the review of #1150, U986, 2026-12-01.
issue: no
---

**The mechanism.** `store.deal` commits the dealt rows, then `deal_cli.deal` reads each track's vocals level from its file. A location that will not decode and an `OSError` from the file are now caught and answer no reading, but any other failure in building the reply leaves the phone with an error while its tracks are held for `swipe.unanswered_days`.

**Measured cost.** Driven by the reviewer with a `file://nas` location before the fix; no other producer is known.

**Closes when:** the reply is built before the deal is committed, or a failed reply takes the deal back. Ledger only.
