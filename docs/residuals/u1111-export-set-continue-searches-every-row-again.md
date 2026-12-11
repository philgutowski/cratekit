---
title: export set's continue matches every row again, so a search that answers otherwise makes its gate stale
found: at the review of #1480, U1111, 2026-12-11.
issue: yes
---

**The mechanism.** The same shape U1111 fixed in `setbuild --from-sets`, one
module over: `export set` calls `set_match.match_rows` on every invocation
(`src/cratekit/export/set_cli.py`, the plan before its gate), so a continued
run searches the provider again for every row, and a row whose search answers
otherwise a minute later changes the write set and the digest.

**Measured cost.** Driven on fakes: `export set` on a five row list, then the
fifth row gains an exact hit, then `run decide ... apply --continue`: the run
refused DECISION_STALE after five more searches, writing nothing. On a long set
the provider's drift can keep the gate from ever applying, as A263 met at
sitting 125 with from-sets, so a workflow a DJ needs may not finish.

**Closes when:** `export set` freezes its matched rows on the run at the gate,
as U1111 does (`RunState.frozen`), and a continue decides only the write set
from them. Earns an issue: a workflow a DJ needs cannot finish (board bar c).
