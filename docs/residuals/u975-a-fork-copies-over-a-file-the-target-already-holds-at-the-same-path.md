---
title: A fork copies over a file the target already holds at the same path
found: at the review of #1105, U975, round one, 2026-11-30.
issue: no
---

**The mechanism.** `assert_fork_target` in `cli/fork.py` refuses a target
holding a library state folder or a database where this library's lands, as
the brief asks, and nothing else. The music half is an `rclone copy`, which
replaces a file of the same relative path that differs. Its own steps say
"name an empty drive", which the gate does not hold the target to.

**Measured cost.** Driven by the round one review with a hand made target
holding its own `Music/...flac` and `PIONEER/USBANLZ/...DAT`: both ended with
the source's bytes, nothing refused. The real producer, a drive that already
carries a rekordbox export or another person's music, was not driven.

**Closes when:** the gate refuses a target holding any file the music half
would write, or the copy is told to leave existing files alone and the check
names them, with a test.
