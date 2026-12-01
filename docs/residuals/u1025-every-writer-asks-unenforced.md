---
title: Nothing fails when a new automatic writer of a file's genre does not ask the hand mark
found: at review round one of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** The rule in `write/hand_marks.py` is that every automatic writer of a marked field asks `is_hand_set`. Ten call sites write the genre tag today: two mark (`genre_set`, `suggest`), two ask (`retag`, `remap`), two are a person's own act by the card's decision (`taxonomy_word` alias, `organize` mirror edits), two fill only a blank genre (`tag.py`, `guess.py`), and two put back a recorded value (`restore_tags`, `adopt/revert`). No test lists them, so an eleventh can skip the rule silently, and #1243's energy writers will need the same census.

**Measured cost.** None driven; a guard on a future path.

**Closes when:** a static test enumerates every `write_genre` and `write_tags` call naming `genre` under `src` and holds each to one of the classes above. Ledger only.
