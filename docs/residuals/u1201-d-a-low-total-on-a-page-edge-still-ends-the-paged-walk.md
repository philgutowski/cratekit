---
title: The paged walk still ends early when a stale declared total falls exactly on the end of a page that hides a track
found: at round one of the review of #1711, U1201, 2026-12-22.
issue: no
---

**The mechanism.** `paginate` (`acquire/listing.py`) walks past a declared
total only once it has read more than that. With 100 declared, 158 held and
one of the first hundred hidden, the first page holds 99, which is not above
100, so the walk ends there as it did before U1201.

**Measured cost.** Driven on the fake provider: 99 tracks read and 100
declared, so a write by position refuses as short by one, nothing sent. A
plain listing reads as withholding one track.

**Closes when:** a sitting meets it. Ledger only.
