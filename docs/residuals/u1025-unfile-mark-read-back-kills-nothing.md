---
title: No test fails when organize's unfile stops reading back that the hand mark it cleared is gone
found: at review round two of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** `organize/mirror_edits.py: _write_tags` clears the hand mark of every field an unfile clears and reads back that none is still marked. Replacing that read back with `True` kills no test in `tests/test_organize_mirror_edits.py` (97 passed). The read back now asks `hand_marks.is_hand_set`, so a file whose tags cannot be read reads as still marked and is named untagged.

**Measured cost.** Not driven: six containers were driven and none produces a clear that reports success and leaves the mark.

**Closes when:** a test drives a clear that leaves the mark. Ledger only.
