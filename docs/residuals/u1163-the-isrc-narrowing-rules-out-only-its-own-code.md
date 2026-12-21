---
title: The page bound narrowing rules out other releases under the candidate's own ISRC, not another recording past the cut
found: at the build of #1650, U1163, 2026-12-21.
issue: no
---

**The mechanism.** `set_match._narrowed` takes the one exact candidate of a
search that filled its page bound when the account's ISRC route, with
`agree`, names that candidate alone. That proves no other release of the same
code agrees with the row; it cannot see an exact match under another code that
the provider served past the bound, such as a later re-recording billed under
the same title and version. The brief's other narrowing, the search asked
again with the version words quoted, was not built, since the provider's
quoting is not known in the cloud.

**Measured cost.** Driven on fakes by the round one review (one exact match served
alone across the bound, another code's exact match just past it, taken as
`narrowed`); not driven against the provider. Every page bound row in
the card's evidence was the right track on inspection.

**Closes when:** an attended sitting reads, for the rows `export set` now
takes as `narrowed`, whether a quoted search returns a short page; if it does,
the quoted search is added as a second check. Ledger only.
