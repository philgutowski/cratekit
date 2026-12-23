---
title: A mirror removal that landed before a later write of the same folder failed is read next as a person's
found: while building R-2992, #1810, 2026-12-23.
issue: yes
---

**The mechanism.** The mirror's removals run after its adds and before the folder's
snapshot. One that landed on a playlist, followed by a removal on the next that
raises, leaves the track in the first playlist's `agreed` though the account no
longer lists it. R-2992 records what the mirror asks to add, never what it takes off.

**Measured cost.** Driven through organize on the disposable library and the strict
fake, the raise a patched fake's: two rows are unfiled in rekordbox, the first
playlist's track comes off, the second removal raises, and the first row is then
filed back where it was. The next `crate organize` plans "taken off on the account"
and unfiles the row, an edit nobody made. The code is the same without R-2992.

The opposite cost, driven by the reviewer with and without R-2992: a row moved from Low
to High of one genre in rekordbox, its add and its removal both landed, the removal's
own call then raised or the next one did, and the row was then unfiled. The next
organize plans "taken off Low on the account, left in High" and files it back.

**Closes when:** a track the mirror took off leaves the playlist's snapshot as the
removal lands, or is recorded before it is sent, driven through organize with a raise
on the folder's next removal and with one after a landed removal. It earns an issue,
since the product then takes a row out of a playlist a person filed it in.
