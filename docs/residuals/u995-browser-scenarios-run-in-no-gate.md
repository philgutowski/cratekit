---
title: The phone screen's browser scenarios run in no gate, and its mutation rows were measured outside the driver
found: at the build of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** The swipe app's phone screen is held by two halves.
`tests/test_swipe_web.py` holds its static checks and is in the battery. Its
browser scenarios, `tests/browser/swipe_app.cjs`, are not: a machine without
Node Playwright could only skip them, and `tests/test_pending_units.py`
refuses a skip built outside `tests/_pending.py`. The card allowed a CI job
for them, and the session that built it was refused the write of a workflow,
so a later change to the screen is held only by whoever remembers to run
`node tests/browser/swipe_app.cjs --all`. For the same reason the unit's
mutation rows were measured by running every scenario once per row, since
`scripts/mutate.py` drives pytest only.

**Measured cost.** None to a person today; a regression in the screen's
behaviour would merge unseen. Twenty four scenarios pass at the merge.

**Closes when:** a workflow under `.github/workflows/` runs
`node tests/browser/swipe_app.cjs --all` on every pull request that touches
`src/cratekit/swipe/web/` or `tests/browser/` (Playwright 1.63 and Chromium
installed in the job), or the driver learns a node runner. Ledger only: a
maintainer facing gap.
