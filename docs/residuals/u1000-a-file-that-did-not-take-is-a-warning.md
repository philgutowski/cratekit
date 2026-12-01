---
title: A genre chosen whose file did not take is a warning in swipe apply, where tag set refuses
found: at the review of #1164, U1000, 2026-12-01.
issue: no
---

**The mechanism.** `crate tag set` refuses `tag-set-unwritten` when a file moved
since the plan, refused the write or read back wrong, after the rest landed
(`src/cratekit/tagging/genre_set_cli.py`). `swipe apply` calls the same writer and
reads the same `FilesWritten`, but leaves those answers waiting, says so under
`swipe-apply-genre-waits`, and the pass exits 0, since a refusal there would come
after the favourites and could not stop what already landed. It is a conservative
call of U1000's, recorded because the card says every refusal `tag set` makes
stands.

**Measured cost.** Driven at the engine level only
(`tests/test_swipe_genres.py`, a file rewritten between plan and write): the answer
waits and is named, nothing is lost, and the next pass tries again. An exit 0 over a
named warning is the cost; a script reading only the exit code is told the pass was
clean.

**Closes when:** the pass exits with `tag set`'s refusal code over the warning once
everything else is settled, or the card's wording is amended. Ledger only.
