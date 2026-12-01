---
title: ensure_my_tag_value mints a djmdMyTag id as an int, the shape the link table's fix removed
found: at review round two of #1196, R-2277, 2026-12-01.
issue: no
---

**The mechanism.** `rb_nodes.ensure_my_tag_value` creates a `djmdMyTag` row with `ID=db.generate_unused_id(..., is_28_bit=True)`, an int, while every row read back carries a text id. Round one of R-2277 found the same shape in `add_my_tag`, where an int link id beside a marked link in one flush made the commit raise `Could not sort objects by primary key`, and fixed it there with `str()`. A clash in `djmdMyTag` needs an existing text keyed row of that table dirtied in the same flush, and no writer in `src` modifies an existing `djmdMyTag` row.

**Measured cost.** None. Two mixed passes that create int keyed values beside marked links were driven and neither produces it; reachability is otherwise unmeasured.

**Closes when:** the id is coerced to text at its source, `ID=str(...)`, as `docs/solutions/database-writes` prescribes for a minted content id, with a test. Ledger only.
