---
title: A music file taken away by `crate delete review`, written by `crate adopt apply` or a restore, tagged or downloaded into staging, or moved with its whole folder by `crate intake shelve`, beside a rehearsal that watches its folder is still said to be the rehearsal's own write
found: building #1830, R-3013, 2026-12-23.
issue: no
---

**The mechanism.** What R-3013 left. The journal (`file_steps.jsonl`) takes any step
a verb hands it, so each of these is a call not yet made: the files `crate delete
review` trashes; `adopt apply` and its revert, in `adopt/revert.py`; `acquire
bandcamp-fetch` and `acquire fallback`, which tag and rename in staging, and every
download that lands a file there, which `intake land --rehearse` watches; a staged
file converted or set aside as the second copy of one recording; and the parts `master
split` writes. A restore's file half is core's, which may not reach the notes.
`intake shelve` renames a whole folder, and a step names one file.
`tests/test_music_file_writers.py` lists each of them as left, with why, but the
files copied or encoded into place, which it does not read.

A new folder a verb brought files to is that verb's only where every entry in it is a
file the verb brought, so one holding a further new folder stays the defect. So does a folder under the
watched one that ends with the names it began with, a file brought to it and taken out
again or one put where another was, each step noted.

**Measured cost.** `tag second` and `name apply` were driven before the change and
answered `internal-error`, "a rehearsal changed the live folder"; those left take the
same path and were read, not driven. Nothing is lost: the person is told something
false and rehearses again.

**Closes when:** each writer in `LEFT` and `RENAMES_LEFT` whose folder a rehearsal
watches notes its files, driven beside one. Ledger only until a sitting meets it, since
the verbs a sitting runs most are taken.
