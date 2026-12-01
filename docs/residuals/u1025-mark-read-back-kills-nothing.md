---
title: No test fails when tag set or tag suggest stops reading back the hand mark it wrote
found: at review round one of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** `genre_set.write_files` and `suggest.write_files` read the `genrehand` mark back after the one write and name a file `wrong` when it does not carry it. Removing either read back kills no test (rows M1 and M2 of the round's mutation table, 545 collected, 0 failed). Writing the genre and the mark in two `write_tags` calls instead of one also kills nothing (M19).

**Measured cost.** Not driven to a failure: six containers were driven and none reports a write that lacks the mark. The cost would be a genre a person set left unmarked, and so open to `tag retag` and `tag remap`.

**Closes when:** a test drives a writer that takes the genre and drops the mark, and one that fails between two writes. Ledger only.
