---
title: Rows whose file will not cut take the night's clip cap again every night
found: at the review of #1301, U1040, 2026-12-02.
issue: no
---

**The mechanism.** A row whose file ffmpeg cannot decode leaves no index entry, so `clips_cli._uncut` offers it again each night, and `cut_for` takes the first `swipe.night_clips` uncut rows in identifier order. Undecodable rows at the head of the library are retried every firing and take cap slots before rows that would cut.

**Measured cost.** Driven at the round one review with `swipe.night_clips = 2` and two undecodable rows first: three nights cut nothing and the index stayed empty. At the default 500 it needs 500 such rows at the head; how many rows fail in the library of record is unmeasured.

**Closes when:** a failed cut is remembered by the file's fingerprint and passed over until the file changes, or failed rows go to the back of the night's order, with a test of a cap filled by failing rows.
