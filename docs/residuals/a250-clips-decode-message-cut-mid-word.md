---
title: A clip ffmpeg cannot decode is reported with ffmpeg's message cut mid word, so the reason reads "cessing input"
found: at attended sitting 115, 2026-12-02, A250 (#1240), `crate swipe clips --all`.
issue: no
---

**The mechanism.** `cratekit.analysis.decode` raises `DecodeFailed` with the last 400 characters of what ffmpeg wrote (`said[-400:]`). ffmpeg's FLAC decoder ends with two long thread lines, so the 400 characters start inside the line that names the error, and the reason shown begins mid word: "ffmpeg could not decode the file: cessing input", the tail of "Invalid data found when processing input", followed by the raw thread lines.

**Measured cost.** Sitting 115's `crate swipe clips --all` (run `2026-12-02T00:46:04Z-fb8b5867bbd3c534`) left 3 of 11009 rows uncut, each a FLAC, and printed this reason for each in the run's output and its failing checks. A reader learns the file would not decode but not why without the raw lines; the three files were not opened further.

**Closes when:** the decode failure names ffmpeg's error line whole (for example the last line that names an error rather than a fixed character count), read on a file ffmpeg refuses. Ledger only: the outcome is right, only its wording is cut.
