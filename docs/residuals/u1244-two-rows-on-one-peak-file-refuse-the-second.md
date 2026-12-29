---
title: tag energy over two rows that name one Peak marked file writes the file for the first and then says the second's kept its level and marks
found: at the review of #2029, U1244, 2026-12-29.
issue: no
---

**The mechanism.** Both rows are planned with the Peak mark the file carried.
The first write takes it off, so `mirror_edits._write_tags` finds the mark moved
at the second and does not write it, and the run refuses `tag-energy-unwritten`
in words that say the file kept its level and marks. A file with no Peak mark is
written for both.

**Measured cost.** Driven by the reviewer on a fixture given two rows on one
path: one untrue sentence, and a second run, which finished the job. No verb is
known to make two rows on one file.

**Closes when:** a file named by two rows of one plan is written once and both
rows move, or the refusal says what the file reads. Ledger only.

R-2413 names the same writer for another reason, guards no test kills.
