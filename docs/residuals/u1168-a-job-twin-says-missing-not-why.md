---
title: A hand job's twin names a track it leaves off as missing, never as refused, rejected or waiting
found: at the review of #1661, U1168, 2026-12-22.
issue: no
---

**The mechanism.** `mark_cli._read_now` settles a hand job's track refused for good, waiting on an open question, or answered rejected, and `twin_job` then plans the twin, but it returns only a `Whole`: the reason each track was settled without (`_Playlist.rejected`, `_Playlist.left`) is not carried to `twins_cli`. The gate names the left off tracks through the twin's own misses and its `sync-twins-missing` note, as "the library holds no row for it". And a track is left off only because the twin's matcher finds no row for it: a rejected other version whose row carries the account track's ISRC would be matched into the twin. That case was not driven.

**Measured cost.** Driven: the rejected and refused scenarios of `tests/test_owned_whole_twins.py` name the track on the gate as missing, never as rejected or refused. No false statement was driven; the reason is unsaid. The shared ISRC case is unmeasured.

**Closes when:** the twin's gate says why each left off track was settled, carried from `_read_now`, and a rejected version a row matches by ISRC is kept off the twin, with a test of each. Ledger only.
