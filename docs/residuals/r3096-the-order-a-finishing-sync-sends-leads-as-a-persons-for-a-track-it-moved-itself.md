---
title: Where the sync that finishes a stopped sync pair sends the rest of the order while Tidal gives a track no title, the stopped order leads as the person's own over one made in rekordbox since
found: at the build of R-3096, #1914, 2026-12-25.
issue: yes
---

**The mechanism.** A track not read that stands elsewhere than in the order last kept is kept as moved by a
person (`pair_write._unseen`, R-3042). Where the sync that finds it so also sends the rest of the stopped
order, it puts that track where the stopped order has it, so the person's move is no longer on Tidal, and the
record still says that one is owed. Once the track reads, Tidal's order leads for it, and that is the stopped
one. R-3096's own rule asks whether the sync sends an order and keeps nothing where it does; the older one
does not ask. R-3050 is of the same function with no stop among its syncs.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3096. A pair synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped at its second move; track 2 served with no title and Tidal put
to 2, 1, 4, 3; a sync that skipped rekordbox finished the order, and Tidal stood as 3, 1, 4, 2; then 2 reads and
rekordbox is put to 4, 1, 2, 3: both sides end 3, 1, 4, 2, the stopped order, which nobody made last, and the
pair is said synced. No track is lost.

**Closes when:** a sync that moves such a track itself keeps no move of it, or keeps it where the person put it,
driven through `sync pair`. An issue: the last order a person made is undone and the pair said synced.
