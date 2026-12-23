---
title: The tombstone a later swipe pass writes for a stopped dislike, in a folder a rehearsal does not watch, is still said to be the rehearsal's own write
found: building #1819, R-3001, 2026-12-23.
issue: yes
---

**The mechanism.** A pass that stopped after a disliked row left the collection
leaves its file to a later pass, which trashes it with the database as it was.
That pass opens no session of its own: it adds its step to the record of the
removal, which the library held before the rehearsal began, and it writes the
version's tombstone, `coupled/tombstones.json`. `rehearsal_scoped.assert_state_untouched`
excuses a record only where it is new, and no step names the tombstones, so
both files are said to be the rehearsal's own write where it watches no folder
that moved. The music file itself is told apart by R-2987.

**Measured cost.** Driven on a disposable library through the real service, a
dislike stopped before its file and finished beside the check: `internal-error`,
"a rehearsal changed the live library state", naming the record and the
tombstones. Nothing is lost; the person is told something false and rehearses
again. It takes a pass that stopped part way, so it is rare, and how often it
happens on the Mac is unmeasured.

**Closes when:** the tombstones are noted beside the file they are written for,
and each step also keeps its record as it stood before it, so a record the
witness listed is followed as any other file is. It meets the board bar by (b),
something false is said of what happened.
