---
title: A split's stray file check compares names exactly, so a volume that changes their case or Unicode form can refuse a rerun
found: at the review of #1537, U1123, 2026-12-14.
issue: no
---

**The mechanism.** Before any write, `master split` refuses a format folder holding a visible file it would not write, comparing each entry's path with its planned outputs exactly. An HFS+ volume stores names decomposed, and a case insensitive volume keeps a file under its old case, so the split's own earlier files can read as strays. Simulated on Linux by the reviewer: DJs with accented names, their outputs renamed to the decomposed form, a rerun under `--overwrite` refused naming its own files.

**Measured cost.** Not driven on a real HFS+ or case insensitive volume; the refusal names the files and nothing is written, so the cost is a rerun into another folder.

**Closes when:** an entry is planned when it is the same file as a planned output (`os.path.samefile`) or its name matches after normalising case and Unicode form. Ledger only.
