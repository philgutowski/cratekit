---
title: A fresh sync mark with nothing to plan still opens its gate, so an owed mark the verb plans nothing for is withdrawn and offered in turn
found: at the review of #1516, R-2669, 2026-12-12.
issue: no
---

**The mechanism.** `sync mark` asks `sync.mark.confirm` on a new run even when it plans no playlist to mark (`sync/mark_cli.py`, `sync_mark`), and since R-2669 withdraws that gate only when the same run is planned again in place. The pass's owned step owes the mark while `sync land` reads the playlist unmarked (`cli/sync_land.py`, `_owned`). If the two readings ever differ, the step plans a fresh run at a gate that marks nothing, withdraws it on the next pass, and plans a fresh one again on the pass after, one more withdrawn run record each time. The legacy `DOWNLOADED ` prefix was one such difference, and R-2669 now reads the playlist as the mark does.

**Measured cost.** Driven in the review with the legacy prefix, before the fix: passes 2 and 4 withdrew, passes 3 and 5 offered an Apply that marks nothing under a new run. With the prefix read as the mark reads it, no other difference was driven, so the reachability is unmeasured. The base offered that Apply on every pass.

**Closes when:** a fresh `sync mark` with nothing to plan ends NO_OP with no gate, as `sync twins` does, or the pass owes a mark only by the verb's own plan.
