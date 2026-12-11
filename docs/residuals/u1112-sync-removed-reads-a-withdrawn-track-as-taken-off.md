---
title: crate sync removed reads a track the service withdrew from a downloaded playlist as one a person took off, and offers it for removal from the collection
found: at the review of #1490, U1112, 2026-12-11, round one (pattern five).
issue: yes
---

**The mechanism.** `src/cratekit/sync/removed.py` treats any track gone from a
downloaded account playlist as taken off and offers it to Remove from
Collection under `sync.removed.confirm`, which the crate-sync skill answers as
`session`. It asks the catalogue nothing, so a track the service withdrew or
swapped for another release of the same recording reads exactly as a person's
removal. U1112 settled this for `crate sync pair` only.

**Measured cost.** Read and driven by the review: the input of
`test_a_new_track_taken_off_is_offered_and_an_owned_one_is_kept_as_held_before`
cannot be told from a withdrawal, and the verb offers the track. The keep
folders still protect a GIG READY twin's rows. Whether a live withdrawal has
reached it is unmeasured; the cost, a library file moved to the Trash that no
person chose to remove, is the board bar's first.

**Closes when:** `sync removed` reads a gone track as U1112's pair sync does:
relinked by ISRC, kept when the catalogue no longer offers it, offered for
removal only when the catalogue still does.
