---
title: A pair whose stopped write left nothing known on the account is left out for six hours where the one track there now is right
found: round two's review of R-2995, #1811, 2026-12-23.
issue: no
---

**The mechanism.** Where a stopped write is known to have left nothing on the
account and the playlist now lists one track the last sync recorded there, that
track is either an old read or right: put back by a person, or added by the pair
and never named by the provider. No later read tells them apart, so a new
`crate sync pair` leaves the pair out, as it does for the shapes R-2975 records.

**Measured cost.** Driven on fakes through `sync pair`. A playlist emptied by a
stopped write, its first row put back in rekordbox, the add landed unnamed and its
read back lost: two new syncs left the pair out, where before R-2995 the next one
finished it. The other pairs sync, the message says why, and the pair syncs once six
hours have passed.

**Closes when:** the version tag A297 (#1748) reads tells an old list from the
current one, as R-2975 says. Ledger only: a wait on one pair, said, and nothing lost.
