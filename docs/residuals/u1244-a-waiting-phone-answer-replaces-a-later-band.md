---
title: A phone's energy answer still waiting to apply replaces a band set later at the Mac with tag energy
found: at the build of #2029, U1244, 2026-12-29.
issue: no
---

**The mechanism.** `swipe/energies.py` plans every recorded answer it has not
applied against the file's level as it stands, and asks nothing of the day on
the file's hand mark. A phone answer given before the `tag energy` run and
applied after it is planned as a fresh move.

**Measured cost.** Driven on a fixture library: a track answered Low on the
phone, then given a level in High with today's hand mark, was filed back into
Low by the next `swipe apply`, level and mark with it. Both values were set by
a person, so no automatic pass overrode one, and running `tag energy` again
puts the later choice back.

**Closes when:** an answer older than the file's hand mark is reported as
passed over and not applied. The mark holds a day and not a time, so two on
one day need a rule of their own. Ledger only: it takes both routes for one
track between two syncs.
