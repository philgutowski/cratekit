---
title: A leftover answered for the other version that a pass's download refuses for good is listed and downloaded again at every pass
found: at the review of #1436, R-2577, 2026-12-09.
issue: no
---

**The mechanism.** `to_download` in `src/cratekit/sync/leftovers.py` joins
every asked entry whose question a person answered for the other version to
the next pass's `intake missing --run` list. When that pass's download
refuses the track for good (lossy only, not found), the entry stays asked
and answered, so the following pass joins it again, and `crate sync
leftovers` still says a pass downloads it.

**Measured cost.** Driven by the review through `intake missing --run`: pass
one listed the track, its download declined it `lossy-refused`, and pass two
listed it again. One futile download per pass and a land warning that counts
it, with nothing lost; `sync land` itself was not driven.

**Closes when:** a joined entry whose track a later pass's download refused
for good (`acquire.cli.settled_for_good` over that pass's download jobs) is
left out of the join and said so in `sync leftovers`, or turned into a
refused entry. Ledger only: the cost is a repeated refusal, never a lost or
wrong track.
