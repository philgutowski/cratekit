---
title: The write intent guard passes caller shapes src does not hold today, and checks its declared ends by name only
found: at the review of #1124, R-2132, 2026-12-01.
issue: no
---

**The mechanism.** `tests/_write_intent.py` traces each `commit_guarded`
handle back to its `open_db` from the source. The review planted 29 caller
shapes and found 17 where a read handle reaches the commit and the guard
stays green, among them a parameter also bound locally, an explicit
`__init__` built positionally, a commit through a local alias or a lazy
accessor, a caller held in a table, a flag reassigned before the open or
passed through double star options, and a dataclass field reassigned in a
method. Beside them: `_callers` reports an unfollowed end only when it finds
no caller at all, so `favorites.backfill:apply`, run as `engine.apply` by
`favorites.spine`, is followed to one caller in `land_native` and its spine
path is dropped without saying so; an open with `require_closed=True` and
`check_app_version=False` counts as write intent though it skips the pin and
the probe; `DECLARED_UNFOLLOWED` is keyed by where the trace stopped and
the commit, so a declared site changed to open to read keeps the guard
green; `test_every_commit_in_src_is_traced` compares the resolver's list of
commits with itself; a correct early return opener (`if write: return
open_db(..., require_closed=True)`) is blamed, the safe direction; and the
src assertions take about 8.6 seconds alone, under the ten second bar.

**Measured cost.** None today. The review's audit of the 28 commit calls in
`src` found none of the 17 shapes, no `check_app_version=False` beside
`require_closed=True`, and a runtime recorder over the full suite saw 1701
commits, every one on a handle opened with write intent. A later change in
one of these shapes would pass the static guard unjudged; the behaviour
tests in `tests/test_tree_write_intent.py` hold only the three tree writes.

**Closes when:** the guard is backed by a runtime check (every handle
`commit_guarded` takes was opened with write intent and the version check,
asserted in `rb_writer` itself or by a suite wide fixture), or the trace
says an end for every shape it cannot follow, reads `check_app_version`
beside `require_closed`, and checks each declared end's open at its site.
Ledger only.
