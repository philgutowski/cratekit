---
title: The Approve confirm on a run's second approval says the rekordbox library changes when the first was skipped and only the account is written
found: at the review of #1409, U1083, 2026-12-08.
issue: no
---

**The mechanism.** `GateScreen.confirmation` adds `This changes the rekordbox
library.` when the gate's `writes_database` is true, and the engine sets that
per verb, not per gate. On a run of two approvals, `sync.pair`'s or
`organize`'s, the account gate carries it although the account approval alone
writes the account, so after a Skip or a Dismiss of the rekordbox approval the
account's Approve still says the library changes. Base said the same in its
own words (`This writes the rekordbox database`).

**Measured cost.** Driven by the review on `sync.pair` with the app's exact
call: Skip on `sync.pair.rekordbox`, then Approve on `sync.pair.account`
said the library changes and the engine reported 0 added and 0 taken off in
rekordbox. The person is told of a write that does not happen; nothing is
lost.

**Closes when:** the engine says per gate whether the answer writes the
database, and the confirm reads that. Ledger only.
