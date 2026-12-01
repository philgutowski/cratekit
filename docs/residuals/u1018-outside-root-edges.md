---
title: analyze adopt's outside-root leave reads a gone volume as outside, misses dots after a link below the root, and changes what every scope leaves
found: at review round two of #1220, U1018, 2026-12-01.
issue: no
---

**The mechanism.** `analysis/head_adopt.py`, `_resolved`, leaves a row whose
resolved file `adopt/scan.py` `within_root` does not place under the library
root. It is shared by every scope, so the session, pass and INBOX / Analyze
scopes leave such a row too, where main stamped it; the brief asked for the
other scopes to plan exactly as before. `within_root` reads names before it
asks the disk, so a recorded path `<root>/link/../X.flac`, with `link` a link
to a folder outside the root, reads as inside and its file is written; and a
root reached by a link whose volume is gone answers `outside-root` where the
file is only missing.

**Measured cost.** Driven at review round two on `_resolved` and through the
verb with rows moved by SQL: a rule target outside the root is left in every
scope (main wrote it); the link and dots path is written outside the root on
main and on the branch alike; the gone volume is named `outside-root` instead
of `file-missing`, and nothing is written. A landing's own rows are recorded
under the root by name and never reach the walk; no producer of a hand added
row under a rule out of the root, of a dotted recorded path, or of a missing
volume at plan time was driven.

**Closes when:** `within_root` resolves a path's links before it compares
names, a directory that cannot be asked is named as unread rather than
outside, and the record says whether the landing scopes keep the leave.
Ledger only.
