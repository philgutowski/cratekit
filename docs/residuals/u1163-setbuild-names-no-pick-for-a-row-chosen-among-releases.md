---
title: setbuild --from-sets shows no picked words for a row export set's matching chose among releases or narrowed
found: at the review of #1650, U1163, 2026-12-21.
issue: no
---

**The mechanism.** `setbuilder/from_sets.py` builds each `Pick` from
`set_match.match_rows`'s rows and carries `how`, so its gate names the row as
`matched: same-recording` or `narrowed`, but not `SetRow.chosen`, so its
`picked` field is empty for those rows.

**Measured cost.** Read, not driven. The gate still names how the row matched;
only the words saying which release and why are missing there.

**Closes when:** `from_sets` carries `chosen` into its pick's `picked` text.
Ledger only.
