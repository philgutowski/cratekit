---
title: A tag remap item left as set by hand can name the word of one record and the genre wanted by another
found: at review round two of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** `remap._settle` turns a planned write on a marked file into a `set-by-hand` item through `left`, which takes `word` and `recorded` from the last record in force while `wanted` comes from the record that explains the file. With two catalogue records on one file (`Pop` wrote `Dance / Pop`, `Alternative` wrote `NonElectronic`) the marked item shows `Alternative` and `NonElectronic` beside a wanted `NonElectronic / Pop`. Neither that item's `wanted` nor the order of the mark against the comparison is pinned by a test (mutations M4 and M5 of round two, 195 passed).

**Measured cost.** Nothing is written; the listed item reads inconsistently. No verb was driven to two such records on one file.

**Closes when:** the item takes `of=` the explaining record, and a test pins the item and the order. Ledger only.
