---
title: An order a person made on Tidal and undid since the last sync that wrote both sides, served again after a stopped sync pair while a track has no title, is kept as theirs
found: at the review of R-3096, #1914, 2026-12-25.
issue: no
---

**The mechanism.** `pair_write._moved_off` keeps a move off where the stop left Tidal unless the list is an order
Tidal is known to have stood in. One made and undone with no sync between is in no record, and its listings are
those of a person's move that stands.

**Measured cost.** Driven on fakes through `sync pair`, the snapshot seven hours old. Synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped once its moves had landed; Tidal put to 2, 3, 1, 4 and back; 2
served with no title and that undone order served at two syncs that skipped rekordbox and at the next; rekordbox put
to 4, 1, 2, 3: both sides end 2, 3, 1, 4, where they ended 4, 1, 2, 3 before R-3096. Of 30 such histories 27 end in
the undone order, and 18 did before, since a skipped sync ahead of the move already led there (R-3042). Once Tidal
serves its true order by the next sync that writes, the last rekordbox order leads. No track is lost.

**Closes when:** something other than the list says when Tidal's order was made. No issue: no list tells it from
the move R-3096 keeps, and it takes an old list served at every sync until the order is written.
