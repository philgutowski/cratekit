---
title: The gate of a sync pair says Tidal's order puts a row back before a track with no title that it was put just before in rekordbox, where a person has since moved or taken off that row there
found: at the merge review of R-3133, #1956, 2026-12-29.
issue: no
---

**The mechanism.** The sentence is said by the rows as the skipped sync kept them (`before_unread` in `pair_plan`), and not by rekordbox's rows now. Another row put in for one of them reads so too.

**Measured cost.** Four of the 829 histories the review drove on fakes, the same four on `main`: a pair synced as 2, 3, 4, 1 with 1 served with no title; 6 put behind 4 in rekordbox, rekordbox skipped; 6 taken off in rekordbox and Tidal skipped. The orders written are the same as without the sentence. No track is lost.

**Closes when:** the sentence is asked of the rows rekordbox holds now. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
