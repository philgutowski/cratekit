---
title: Where the sync that puts a row before a track Tidal lists with no title or artist stops among its moves on Tidal, a move a person makes there next is undone on both sides
found: at the review of the merge of R-3130, #1953, 2026-12-29.
issue: no
---

**The mechanism.** A row a sync that skipped rekordbox added goes before the unread track by an order sent to Tidal. Stopped among its moves, that order leaves Tidal as neither side had it, and a move the person makes there next is not told from the order's own, so rekordbox's order leads. R-3081 reaches it where the unread track is last on Tidal, and R-3130 where it is up the list too, since it sends an order there where none was sent.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 3 served with no title; 5 added in rekordbox just before 3, rekordbox skipped, the next sync stopped at its first move on Tidal, which landed; 4 put just before 1 on Tidal, then three syncs. Both sides end 4, 5, 3, 2, 1. With every track read they end 5, 3, 2, 4, 1, and before R-3130 they ended 3, 5, 2, 4, 1. Of 370 histories the review wrote to reach it, 85 end right only without R-3130's rule; of 3,371 random ones aimed at the rule, 1. Where the unread track is last, synced as 4, 2, 1, 3, all 12 driven end so with the rule and without it. Measured soon after the stop only, not six hours on. No track is lost.

**A stop before its first move takes the unread track along instead**, by R-3131's mechanism, that track keeping its place behind its rekordbox neighbour. A pair synced as 1, 2, 3, 4 with 1 served with no title; 5 added in rekordbox just before 1, rekordbox skipped, 6 added just before 1 and a sync that writes rekordbox too stopped before its first move; 5 then put last on Tidal. Both sides end 2, 3, 4, 6, 1, 5, where without R-3130's rule and with every track read they end 1, 2, 3, 4, 6, 5. With no skipped sync, 5 and 6 added at once, they end so without the rule too. Of 240 random histories aimed at rows added beside such a stop, 3 are of this shape. No track is lost.

**Closes when:** the script above ends 5, 3, 2, 4, 1 through `sync pair`, a stopped order nobody touched still finished. Ledger only, by the board bar: it needs a skipped sync, a stopped one and a track with no title before it, and no track, row or file is lost.
