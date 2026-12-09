---
title: A review question answered for the other version after its playlist is marked has no path to a download, so the leftovers log names the track for good
found: at the build of #1426, U1088, 2026-12-09.
issue: yes
---

**The mechanism.** Since U1088 `sync mark` settles a track whose version
question is still open as asked, and takes its playlist. The existing review
path that downloads the other version is `intake missing` on the next pass,
which lists an offered row answered rejected; but a taken playlist is never
swept again (and `sync unmark` does not make `sync all` offer it), so no pass
lists that track. `crate sync leftovers` keeps the entry and says it was
answered for the other version and that no pass downloads it while the
playlist stays marked (`src/cratekit/sync/leftovers_cli.py`, `OTHER_SAID`).

**Measured cost.** Driven in `tests/test_sync_leftovers.py`
(`test_a_question_answered_for_the_other_version_after_the_mark_says_so`): the
answer is recorded and the track stays in the log; nothing queues it. A DJ who
answers a question after the marks gets the other version only by downloading
it by hand. The crate-sync skill answers every question before the marks, so
an attended pass does not reach it.

**Closes when:** a rejected answer to a question the leftovers log holds queues
the wanted version for download (for example `sync leftovers` offering the
tracks as a list `acquire download` takes, or the mark planning them), and the
entry leaves once it lands.
