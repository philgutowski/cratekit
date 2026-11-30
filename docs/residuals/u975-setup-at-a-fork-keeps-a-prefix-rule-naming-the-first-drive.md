---
title: Setup at a fork leaves a kept location prefix rule that maps the rows onto the first person's drive
found: at the review of #1105, U975, round two, 2026-11-30.
issue: no
---

**The mechanism.** `_propose_prefix_map` in `cli/setup.py` leaves a recorded
`library.location_prefix_map` alone. On a Mac whose configuration was made
for the first library, setup pointed at a finished fork records the fork's
root and identity and keeps the first library's rule, so a row rekordbox
recorded under the base drive resolves under the first person's drive.

**Measured cost.** Driven in two halves by the round two review: setup kept
the rule ("already records 1 rule; left alone"), and a hand written rule of
that shape resolved a row onto the first drive. No verb was driven onto the
first drive's files. The guide now says to remove the rule before running
setup at the fork on such a Mac; the second person's own Mac has no rule to
keep.

**Closes when:** setup at a finished fork sets aside a kept rule whose target
is not under the fork's root and offers the fork's, with a test.
