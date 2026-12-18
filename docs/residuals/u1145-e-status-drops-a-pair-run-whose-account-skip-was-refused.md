---
title: A pair run whose account skip was refused leaves crate status though its approved rekordbox half is unwritten
found: at the review of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** When `run decide RUN sync.pair.account skip --continue` is refused, stale because a list moved or `rehearsal-required` because the write code or the threshold changed, the answer is recorded and the run holds rekordbox `apply` and account `skip` with no open gate and nothing written. `crate status` lists only runs with an open gate or a pending action (`src/cratekit/cli/status.py`, `_run_report`), so the run has no line; only the refusal's envelope says nothing was written. Beside it, after a replan makes the rekordbox answer stale, status names `open gate sync.pair.account` while `gates.waiting` names `sync.pair.rekordbox`, which predates U1145 and which `tests/test_sync_pair_unwritten.py` reads as it stands.

**Measured cost.** Driven at round two on fixtures (a moved list, a changed write code, a lowered threshold): nothing written, no status line. The next pass plans afresh and offers the adds again, so nothing is lost.

**Closes when:** status names a pair run whose rekordbox half is approved and whose account answer was refused, and names the gate `gates.waiting` reads. Ledger only.
