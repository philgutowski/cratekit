---
title: The tombstone identity stamp does not measure the configured lossy marker, so a marker edited between runs hides a deletion from a resumed run
found: at the review of #1320, U1050, 2026-12-02.
issue: no
---

**The mechanism.** From U1050 the recorder reads the head off by the library's
declared template, which includes `naming.lossy_marker`. `identity_scheme`
measures the composition rules on the plain template, so a changed marker
composes a different identity for a marked row under the same stamp, and
`tombstone_predicate` asks by identity rather than by the row.

**Measured cost.** Driven by the round one review: a row recorded under the
marker `[MP3]` is known to the predicate, and under a configuration whose
marker is `[LQ]` the stamp is unchanged and the predicate says not recorded.
`_settle_a_confirmed_absence` would then write a second record and warn that
nothing was moved to the Trash. The producer is a person editing the marker
between a run that trashed and its resume; not driven through a verb.

**Closes when:** the stamp includes the configured template, or the predicate
also asks by the row for a marked title. Ledger only.
