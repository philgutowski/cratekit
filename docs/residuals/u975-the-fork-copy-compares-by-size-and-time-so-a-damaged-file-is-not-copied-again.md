---
title: The fork's copy compares by size and time, so a rerun leaves a damaged file the check keeps refusing
found: at the review of #1105, U975, round one, 2026-11-30.
issue: no
---

**The mechanism.** The music half's `rclone copy` in `cli/fork.py` compares
files by size and modification time, rclone's default; the `rclone check`
after it compares by hash. A file damaged on the target with its size and
time intact fails the check, and a rerun's copy skips it as unchanged, so
the fork stays unfinished on every rerun.

**Measured cost.** Not driven: no rclone in the container, and the stand in
copies every file. Read from rclone's documented defaults by the round one
review.

**Closes when:** the copy passes `--checksum`, or a failed check names the
files that differ and the rerun copies those, measured against real rclone.
