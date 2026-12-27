---
title: A download job settled before R-3149 keeps the account's session identifier in the job database, though nothing prints it
found: at the build of R-3149, #1975, 2026-12-27.
issue: no
---

**The mechanism.** R-3149 takes the identifier out of an error's text where a message is made, and out of a job item's cause as it is read. The leftovers log is rewritten without it, by its next write. The job database is not: the row an older build settled still holds the address, since nothing rewrites a settled item, and a copy of either file a backup took before is as it was.

**Measured cost.** Driven on a fixture: a job item whose stored cause held a made up identifier reads, marks and lists without it, and the row still holds it. A person pays nothing in what they read; the value stands in a file on their own disk. How many rows of a live database hold one was not read, and whether an old identifier still signs a request is out of that card's scope.

**Closes when:** a sitting counts the rows, never printing the value, and either a pass rewrites those causes through `Cause.from_json` and `Cause.to_json` or the database is judged private enough to leave. Ledger only.
