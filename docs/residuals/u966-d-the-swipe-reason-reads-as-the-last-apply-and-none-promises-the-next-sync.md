---
title: The swipe reason is worded as what the last apply found, and none promises a sync that a genre or vocals answer does not get
found: at review round three of #1085, U966, 2026-12-01.
issue: no
---

**The mechanism.** `cratekit.swipe.status.reason` reads the latest
unattended run (`unattended_runs`), not the latest apply (`applied_by`).
`docs/GUIDE.md`'s status section and `CONCEPTS.md`'s glance entry say
`swipes-waiting` means the last unattended *apply* found rekordbox open or a
backup stale, so beside the glance's `last_apply`, an apply that succeeded,
the wording pins the hold on the wrong run. And `reason` answers `none` when
any waiting kind is one an unattended run applies, so a dislike and a genre
waiting together read `none`, which its docstring calls "the next sync
applies them", although the genre answer waits for a person.

**Driven.** `status.reason(['dislike', 'genre'], None, on=True)` returns
`none`. The `status_swipes_waiting` fixture holds an apply on 2025-12-31 and a
later run that waited on rekordbox.

**What this card did.** The menu bar app says "the last unattended run
found", and for `none` "Nothing recorded holds them", promising no sync. The
engine's wording and the `none` code are U1009's, left for its module.

**Cost.** Wording only: nothing is applied or held differently.
