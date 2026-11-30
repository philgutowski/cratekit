---
title: A mount slot that is a symlink to a plain folder is read as a drive away
found: at the review of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** `preflight.slot_holds_a_volume` reads a symlinked slot as
holding a volume only when its target is a mount point, as macOS's boot entry
is. A symlink made by hand under `/Volumes` to an ordinary folder, or to a
folder below another mount, holds none, so `mkdir_private` and the night pass
refuse a path through it as `library-volume-not-mounted`.

**Measured cost.** Driven by the review under a root owned stand in for the
mount folder: the mounted volume, the boot symlink, a symlink to another
mount's root and ordinary storage were all created into; the two symlink
cases were refused. No producer of such a symlink was driven: macOS makes no
such link, and a person would make it by hand. `identity_source` refuses the
same paths on `main` already.

**Closes when:** a slot that is a symlink is read through its target's own
slot rule, or a person reports one. Ledger only.
