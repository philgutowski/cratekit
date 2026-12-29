---
title: A move on Tidal of a track with no title or artist, made between two sync pairs that stopped, is lost where the sync that finishes the order skips rekordbox
found: at the last review of R-3137, #1962, 2026-12-29.
issue: no
---

**The mechanism.** The first stop sent no move. The person then moved the track on Tidal and made an order in
rekordbox, and the second stop's order was made around that move. The sync that finishes it puts the track where the
stopped order has it, so `pair_write._unseen` keeps no move of it (`PairPlan.unread_finished`), and once it
reads rekordbox's order leads. Before R-3137 the move was kept and Tidal's order, the stopped one, led: `main` kept
the track where the person put it, and R-3137 does not.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; rekordbox put to 1, 4, 3, 2 and
the sync stopped before its first move; 4 served with no title, Tidal put to 1, 4, 2, 3, rekordbox to 1, 3, 4, 2; the
sync stopped at its second move with rekordbox skipped, then two that skipped it; 4 reads. Both sides end 1, 3, 4, 2,
before R-3137 1, 4, 3, 2, and with every track read 1, 4, 2, 3, so neither was right. Of 650 histories driven at the
review 8 end so, 6 of them distinct; 45 end right that did not, and none that ended right does not. None of 110 aimed at a
move from before one stop does. No track is lost.

**Tried.** Keeping a move the stopped order was made around, by where each stop began, brings that end back. It undid the
order made last in rekordbox in others, since a stop does not say whether a sync had taken the move already, and it is
not the right end either.

**Closes when:** the script above ends 1, 4, 2, 3 through `sync pair`, `test_nor_does_one_made_between_two_stops_that_the_second_ones_order_was_made_around` holding. Ledger only, by the board bar: it needs two stopped syncs, a skipped side and a track with no title, and no track is lost.
