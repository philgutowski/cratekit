---
title: The read back of tag rows' copy of a hand row's genre and mark kills no test
found: at the mutation table of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** `tagging/rows.py` `copy_files` reads each copied file's genre and hand mark back and names one that does not read as written; mutation M16 of `docs/mutation/u1026.md`, which drops the check, kills none of the 25,328 tests collected. No container the review drove (seven) produces a write that reports success and reads back otherwise.

**Measured cost.** None driven: a copy that did not read back would be counted as copied and recorded, so its row would next read as agreeing with a file that does not carry its genre. No producer was found.

**Closes when:** a test stands in a tag writer that reports success and writes another value, and asserts the row is named and stays a hand row. Ledger only.
