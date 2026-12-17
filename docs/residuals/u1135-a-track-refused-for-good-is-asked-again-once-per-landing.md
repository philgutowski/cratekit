---
title: A set's track refused for good is asked of the provider again once after each landing of the set
found: at the review of the U1135 branch, #1560, 2026-12-17.
issue: no
---

**The mechanism.** `intake land-set` gives each landing of a set a missing list
and a download of its own, numbered by the landings recorded, so the part
after a landing asks afresh. A track the provider refused for good (lossy only,
unavailable) is still missing, so it is listed and asked once more in that
part; refused again, the set reads `landed`, and later runs reuse that part's
download and ask nothing.

**Measured cost.** Driven in `tests/test_intake_land_set.py`: one provider
request per such track after each landing, refused again; nothing downloaded
or misreported.

**Closes when:** a part's missing list leaves out a track an earlier part's
download refused for good, unless a person asks for it again. Ledger only.
