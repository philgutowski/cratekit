---
title: A track Tidal lists with no title or artist, left out of a short listing and moved there meanwhile, loses that move to an order made in rekordbox before Tidal listed it again
found: at the last review of R-3108, #1926, 2026-12-28.
issue: no
---

**The mechanism.** A sync Tidal's order led has let the track's earlier move go (`pair_write._leading`). Tidal then leaves the track out of a short listing, and lists it again at another place. Before R-3108 the earlier move, never let go of, still had Tidal's order lead, which happened to be right; now it leads nothing, and nothing says the track moved while it was not listed.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 4 served with no title; Tidal put to 1, 2, 4, 3, rekordbox to 3, 1, 2, 4, and rekordbox skipped at its gate; a sync with 4 not listed; 4 listed again, first; rekordbox put to 3, 2, 1, 4 and rekordbox skipped. With 4 read again both sides end 3, 2, 1, 4, and before R-3108, and with every track read, 4, 1, 2, 3. One of 750 random histories. No track is lost. The short listing is a fake's.

**Closes when:** that script ends 4, 1, 2, 3 through `sync pair`, `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` holding. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
