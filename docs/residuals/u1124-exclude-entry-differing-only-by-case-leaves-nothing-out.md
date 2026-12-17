---
title: A backup exclude entry differing from the folder only by case or Unicode form leaves nothing out while doctor names it
found: at the review of #1541, U1124, 2026-12-16.
issue: no
---

**The mechanism.** The files walk matches names exactly, and rclone's filters
are case sensitive by default, so `exclude = ["recorded things"]` against a
folder named `Recorded Things`, or a composed name against a decomposed one,
leaves nothing out on either side. Doctor's files portion age still names the
entry as left out. The validator folds case and Unicode form only to refuse
more, never to match the folder on disk.

**Measured cost.** Reasoned from the walk's regex and rclone's documented
default; not driven on macOS or with a real rclone, which the container lacks.
What a person pays is a backup slower than expected, never a file lost: the
folder is sent as before.

**Closes when:** doctor checks each entry against the folder on disk and says
when it names nothing there, or the walk and rclone match case insensitively
on a case insensitive volume. Ledger only: the cost is time, and nothing is
lost or unsent.
