---
title: One file reached through a symlinked folder or another Unicode form of its name is two files in crate report tag-writes
found: at the review of #1464, U1103, 2026-12-10.
issue: no
---

**The mechanism.** The tag write log keys a row on `os.path.abspath` of the path the writer was given, which joins a relative and an absolute spelling but neither resolves a symlinked folder nor folds NFC against NFD names, so `crate report tag-writes` counts such a file twice and its bytes twice, and a file rewritten by two verbs through two spellings is not flagged as rewritten by several verbs.

**Measured cost.** Driven by the review on a seeded pair: 4 rows and 4000 bytes for 2 files. No verb was driven passing two spellings of one file, so reachability is unmeasured; the report overstates, never understates.

**Closes when:** rows key on the resolved, NFC folded path, or the report folds them. Ledger only.
