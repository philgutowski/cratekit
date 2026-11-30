---
title: On Linux a drive mounted one level in and left behind is named one level too deep
found: at the second review of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** Linux's table reads `/media` at one level in and two. When
every slot on the way is there and holds no volume, `preflight.away_slot`
names the deepest, which is right for udisks (`/media/<user>/<drive>`) and
one level too deep for a drive an fstab line mounts at `/media/<drive>`,
named `/media/<drive>/Library`. With `/media/<user>` itself gone, the
shallowest absent slot is named, `/media/<user>`, where udisks would mount
`/media/<user>/<drive>`.

**Measured cost.** Driven by the review on real tmpfs mounts. The refusal is
right in every shape and nothing is made; only the named mount point is off,
in the message and the step. The macOS table, one level in, names the true
`/Volumes/<name>` in all 19 of its rows.

**Closes when:** the slot named is read off what the platform's mounter
makes, or the message names the path and the folder without guessing the
level. Ledger only.
