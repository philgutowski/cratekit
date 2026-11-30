---
title: What diskutil answers for an unlabelled drive, a decomposed name and an exFAT name of 12 to 15 characters was not measured on a Mac
found: at the review of #1117, U981, round one, 2026-11-30.
issue: no
---

**The mechanism.** The fork reads a volume's name and filesystem with
`diskutil info -plist` and renames with `diskutil rename`, both behind seams
the suite drives. Three answers are taken from documentation, not measured: an
unlabelled drive is read as an empty name, so it can be named; a name read
back decomposed is the name typed composed (compared in NFC); and exFAT names
are held to 11 UTF-16 characters, `newfs_exfat(8)`'s limit, where Linux tools
take 15.

**Measured cost.** Not driven against a real volume. A wrong guess refuses
cleanly before the rename (a name kept from a drive that could take it) or
after it with `drive-name-not-taken`, which transfers nothing.

**Closes when:** the attended sitting A245 (#1108) runs the real rename.
Ledger only.

**Also left.** A drive whose name reads empty, or a fork begun before U981
resumed with a name that cannot be read, stores its lasting root as the
mount it was found at, suffixed or not, since there is no name to read the
suffix against (round two, driven with seams only).
