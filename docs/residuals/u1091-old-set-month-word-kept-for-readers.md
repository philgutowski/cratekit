---
title: The set name form before U1091, ending 2-26, is still tried by every reader
found: at the build of #1430, U1091, 2026-12-09.
issue: no
---

**The mechanism.** `batch_name.old_set_month_word` and `old_set_playlist_form`
write nothing; `set_playlist.playlist_names` returns the old form after the new
one, so `set_common._names_for_job`, `set_playlist.name_found` and through them
`export set`, `export set --rename`, a set landing's INBOX playlist and its
account archive still find a set playlist named before U1091.

**Measured cost.** None to a person: two extra candidate names per lookup. The
code is kept only while a playlist made in the old form can still be looked up
by a set job with no frozen name.

**Closes when:** no frozen name and no open set job holds the old form, then
the two functions and the second element of `playlist_names` are removed
(METHOD's Retired code goes). Ledger only.
