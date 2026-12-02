---
title: A recording tombstoned with its head before U1050 and again after holds two records, and lifting it takes two revokes
found: at the review of #1320, U1050, 2026-12-02.
issue: no
---

**The mechanism.** A record written with its head before U1050 keeps its own
identifier, folded on read; a deletion of the same recording after U1050
writes a second record under the headless identity. The consult names the
newer record, and revoking it leaves the older one suppressing the listing.

**Measured cost.** Driven by the round one review: after revoking the named
record, the listing was still suppressed, reported under the older record's
identifier. A second `tombstone list --revoke` lifts it; nothing false is
reported. The sitting 115 metronome is this shape if it is removed again.

**Closes when:** a revoke lifts every record the fold maps to the same
headless identity, or the old records are rewritten. Ledger only.
