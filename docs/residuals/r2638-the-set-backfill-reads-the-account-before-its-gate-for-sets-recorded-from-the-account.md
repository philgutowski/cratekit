---
title: The set backfill reads the account before its gate for every set recorded from the account, on every run
found: at the review of #1489, R-2638, 2026-12-11.
issue: no
---

**The mechanism.** To tell a set left empty by a broken apply from one
`playlist redate --account` recorded (U1105), `_left_empty` in
`src/cratekit/export/set_cli.py` reads the account playlist of each recorded
INSPIRATION set whose ledger holds no added or refused track. A set recorded
from the account never gains a ledger track, so every backfill resolves the
account and reads its playlist before the gate, even when nothing is missing;
before R-2638 such a backfill spent no login. With no provider session stored,
each such set is named as unread for a later sitting rather than the gate
showing nothing to write with no account touched.

**Measured cost.** Driven at the review on fakes: two sets recorded from the
account, nothing missing, one account resolve and two playlist reads before
the gate where main made none. A read costs one provider call per such set.

**Closes when:** the ledger tells a set recorded from the account apart (the
residual on refilling one is the same fix), so only a set `apply_set` recorded
is read. Ledger only: a few reads, nothing written or lost.
