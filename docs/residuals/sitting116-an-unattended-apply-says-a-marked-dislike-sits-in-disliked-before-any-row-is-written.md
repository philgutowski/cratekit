---
title: An unattended swipe apply settles a marked dislike saying it sits in Disliked, while it writes no Disliked row
found: at sitting 116, U998 (#1162), 2026-12-02.
issue: no
---

**The mechanism.** An unattended pass plans no Liked or Disliked write (`plan_apply(mirror=False)`), by design, leaving Disliked to the next pass a person gates. Yet `apply` settles the answer `kept` with `plan.MARKED_WHY`, "marked, so it stays in the collection and sits in Disliked", so `swipe verdicts` and the phone's History say the track is in Disliked when it is not. `marks.marked_before` reads the settled mark, so the next attended apply does add the row.

**Measured cost.** Seen on Stephan Bodzin, Powers of Ten: settled 20:36:25Z by run `2026-12-02T20:36:25Z-f90eec67dbf1143c` as `app`, absent from Disliked (7 rows, all from the morning's attended apply) at 20:48Z. No data is lost; only the reason is wrong until a person's pass runs.

**Closes when:** a mark an unattended pass settled carries its own reason (for example that it joins Disliked at the next attended apply), `marks.marked_before` accepts it, and a test reads both. Ledger only.
