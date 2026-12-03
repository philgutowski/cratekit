---
title: A continued run's progress handoff kills no test since U974 took the one gate its test continued
found: at the review of #1103, U974, 2026-12-03.
issue: no
---

**The mechanism.** `cli.dispatch` hands a continued run its caller's progress writer (`if progress is not None and progress.events: writer = progress.beside(entry.name)`). Its one killing test continued `sync land` across its own gate, `sync.land.without-vocals`, with `run decide --continue` under `--progress json`. U974 deleted that gate, and `sync land` now has no gate of its own, so the test went with it.

**Measured cost.** Review round one prefixed the guard with `False and`. On the base `tests/test_progress_json.py` fails the deleted test. On the branch 219 tests pass across `test_progress_json`, `test_run_decide_continue`, `test_app_fixtures`, `test_label_sync_go` and `test_app_answers_a_gate`. The full suite was not run against the mutation. The cost if the handoff broke: the menu bar app continuing a gate under JSON progress loses its event stream. Nothing breaks it today.

**Closes when:** a test continues a verb that streams progress across a gate that still exists, such as the landing's `intake.land.native` under `label sync --go`, and kills the guard. Ledger only: a maintainer facing gap in coverage.
