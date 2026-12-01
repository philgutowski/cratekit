---
title: the launchctl seam lives twice, in the night schedule and the swipe login item
found: at the build of #1203, U1008, 2026-12-01.
issue: no
---

**The mechanism.** The layer ladder places `cratekit.cli.schedule` in the cli
layer, so `cratekit.swipe.login_item` copies its pattern (the launchctl
runner, the bootout and read back, the agent's environment) rather than
importing it. The two can drift: the schedule's `show` fails on an unusable
agent, where the login item's installed flag reports it under a failing row
and exits 0, and conftest refuses two seams.

**Measured cost.** None to a user today; read from the source at review.

**Closes when:** a third launchd agent arrives, or either copy changes, and
the seam is lifted to one lower layer module both use. Ledger only.
