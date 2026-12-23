---
title: A copy's own keyword rule for a style does not hold back the later Discogs row for it
found: at the review of #1754, U1208, 2026-12-23.
issue: no
---

**The mechanism.** `crate taxonomy upgrade` leaves a later row out when a row,
an alias or a tagging rule of the copy answers the word. A keyword rule,
`[[fuzzy]]`, is routing's and never tagging's, so it is not asked, and the
shipped ones already match three of the six words.

**Measured cost.** Driven with a hand written rule sending "neo soul" to R&B: a
file tagged Neo Soul routes to R&B, and after the upgrade Discogs writes Soul.
Before it Discogs wrote nothing for the word. The gate lists the row first.

**Closes when:** the planner compares a copy's keyword rule with the shipped
one for the word and leaves the row out where a person changed it. Ledger only.
