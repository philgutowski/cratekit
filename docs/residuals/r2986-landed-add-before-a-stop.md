---
title: A mirror add that landed before a later write of the same folder failed is read next as a person's
found: at round one of the review of R-2986, #1803, 2026-12-23.
issue: yes
---

**The mechanism.** `mirror.apply` records what each playlist agreed on once every
write of the folder landed. An add that landed on one playlist, followed by a
write to the next that raises, is in no snapshot; and an add whose request landed
and whose call then raised is recorded nowhere. R-2986 records only the adds that
answered and were left unconfirmed.

**Measured cost.** Driven by the reviewer on the stand in, the same on `main`: the
row is then unfiled in rekordbox, and the next `crate organize` plans "put in on the
account", writes the genre back and refiles the track, an edit nobody made. The
raise came from a patched fake, not from the shipped adapter. A track asked for hours
ago and lost, then asked again and landed before such a stop, keeps the older ask's
time and reads the same.

**Closes when:** each track the mirror asks for is recorded as asked for before its
add is sent, or as it lands, and read as the unconfirmed ones are, driven through
organize with a raise on the folder's next playlist and with one after a landed add.
It earns an issue, since the product then writes the library for an edit it made itself.
