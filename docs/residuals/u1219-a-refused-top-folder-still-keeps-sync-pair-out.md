---
title: A top folder the twins' settings map to is left out of sync pair though it is refused as a home
found: at the review of #2001, U1219, 2026-12-29.
issue: no
---

**The mechanism.** Discovery in `sync/pair_discover.py` lists what sits under a top folder
`outbound.twin_homes` or `outbound.twin_name_homes` names by its name alone, and
never asks whether that folder is refused as a home. Two words whose top folders
differ by one invisible mark are not refused by the config check either: one
write makes both folders, and the next move is refused as two of one name.

**Measured cost.** Driven with a word mapped to a keep folder: a playlist made
there by hand is listed under `not paired`, not synced. The base does the same
through `outbound.twin_homes`. It takes a setting that names a folder no twin may
sit in, and the screen says which setting keeps the playlist out.

**Closes when:** the config check or discovery refuses a top folder that is no
home. Ledger only.
