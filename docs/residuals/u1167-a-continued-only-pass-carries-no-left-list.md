---
title: A continued --only pass carries no data.summary.only, so its left list is in the first envelope alone
found: at the review of #1660, U1167, 2026-12-22.
issue: no
---

**The mechanism.** `crate sync land --pass-run RUN` continues a pass from its
own jobs and does not list the account again, so an `--only` pass continued
that way (after the backup acknowledgment, or any stop) reports no
`data.summary.only`; `--only` given again beside `--pass-run` is checked
against the pass's jobs and says so in a row, but rebuilds no block either.
The playlists the pass left are named only by the run that started it.

**Measured cost.** Driven by the review: the continued pass's summary holds
`only` of None. A session that reports from the last envelope alone would
leave the left playlists out of its report; the crate-sync skill now says to
keep the first run's list. Nothing is queued or landed wrongly.

**Closes when:** a continued pass rebuilds `only.taken` from its jobs and
records the left names on its land run, or the account is listed again for
them. Ledger only.
