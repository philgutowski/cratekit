---
title: A restore of a tag set session from before the hand mark can clear a genre and leave a later mark on the file
found: at review round two of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** A `tag set` record written before U1025 keeps no `genrehand`, so a restore leaves the mark as it is by design. When that record's genre is blank and the file now carries a later genre with its mark, the restore clears the genre and leaves the mark, and a pass that fills the blank genre afterwards writes a genre the mark then protects. `tag folder` and `tag guess` neither ask nor clear a mark.

**Measured cost.** Driven on `restore_tags.befores` and `put_back`: the file reads no genre and a mark, `is_hand_set` true. The chain that produces it through the verbs (an old session, an unfile, a later pick, a restore across them) was not driven.

**Closes when:** a restore that clears a marked field clears its mark too, or the fill only writers clear a stale mark in the same write. Ledger only.
