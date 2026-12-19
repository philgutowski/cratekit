---
title: organize --if-writes reads a listed step that could not be read, other than INBOX, as nothing to write
found: at the review of #1630, U1159, 2026-12-19.
issue: no
---

**The mechanism.** `organize/cli.py` `_unread_steps` counts refused steps and INBOX listed unread (`mirror:inbox`) as a plan not whole. The mirror lists the Favorites folder (`mirror:favorites`) both when `placement.resolve_home` refuses and when the favourites playlist sits at the root, by a message alone, and `reading_or_step` lists a database area step when edits on the account were not read. Either, under `--if-writes`, reads as nothing to write: no question, and a waiting offer withdrawn.

**Measured cost.** Not driven: the pass runs the mirror alone, where only Favorites applies, and its producer (a Favorites home that cannot be resolved) was not built. A clean row over a folder not read.

**Closes when:** the mirror marks a listing that is a refusal apart from one that is a state, and `_unread_steps` reads that mark.
