---
title: export set --prune says a recorded track the account's listing leaves out is already off the playlist while it is still on it
found: at the review of #1608, U1151, round two, 2026-12-19.
issue: no
---

**The mechanism.** The provider's playlist listing leaves out a track the
account cannot play (the adapter's `_positions`). `sets._pruned` plans only
recorded tracks the listing names, so a struck line's track that the listing
leaves out is counted under `left in the record` as already off, and is not
taken off. Before round one's fix the settle path sent it through
`remove_tracks`, which refuses `positions-unknown` and says to take the
unplayable track off first.

**Measured cost.** Modelled at round two with `playlist_tracks` and
`track_names` patched to leave a held track out: the screen's line is false for
that track and the struck track stays on the playlist. The producer, an
unplayable track on a set playlist, was not driven against the adapter. A plain
rerun on main reads such a track the same way, as `taken-off`.

**Closes when:** the screen's line says "not on the playlist as the account
lists it", or the prune compares the listing with the playlist's declared count
and names the gap. Ledger only: a wording and a track left, nothing lost.
