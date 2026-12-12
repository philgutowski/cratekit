---
title: A folder named Old under INBOX is read as the Archive's old name whatever [intake_old] declares
found: at the review of #1523, U1120, 2026-12-12.
issue: no
---

**The mechanism.** `rotate.archive_kinds` and `inbox_order.child` read a
folder named `Old` directly under INBOX as the folder Archive replaced
whenever the declared display is not `Old`. With a custom display (`Attic`),
a person's own `Old` is renamed to it when no `Attic` is there, and beside
one its playlists are filed into the years and it reads just above Attic.

**Measured cost.** Driven at round one's review with `display = "Attic"`: the
person's `Old` playlist was planned to be filed. Everything is shown at the
explicit gate and rehearsed, nothing is removed. Reachable only with a custom
display; Phillip's library uses the shipped one, and no other library is
known.

**Closes when:** the legacy name is honoured only when the declared display
is the shipped `Archive`, or a person's taxonomy can name its own legacy
folder. Ledger only.
