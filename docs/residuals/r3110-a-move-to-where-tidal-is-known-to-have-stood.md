---
title: After a sync pair that left rekordbox's order owed, a move on Tidal of a track with no title or artist to where Tidal is known to have had it, or where a sync's own moves passed it, is undone once the track reads
found: at the build and the review of R-3110, #1928, 2026-12-26.
issue: yes
---

**The mechanism.** Such a track carries no date, so where it stands in an old list Tidal serves again reads as a move. So `pair_plan._listed_since` lets it lead over rekordbox's order still owed only where the list stands as in no order Tidal is known to have had since the last whole sync, the orders between that sync's own moves among them (R-3041). A person's order that is also one of those is not told from it until a sync writes both sides, and rekordbox's leads, as it did before R-3110. Nothing at the gate says so. The first build asked this for six hours only, the time an old list may be served for; the review undid a rekordbox order with it, since a skipped sync that read an old list keeps it as the order it left, and the true list after it then read as a move at any later time.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3110: a pair synced as 1, 2, 3, 4 with 1 served with no title; rekordbox put to 1, 4, 2, 3 and rekordbox skipped, which wrote Tidal 1, 4, 2, 3 by way of 4, 1, 2, 3; Tidal put to 4, 1, 2, 3. Two syncs led by rekordbox, then 1 read: both sides end 1, 4, 2, 3. With every track read they end 4, 1, 2, 3. Of 206 random histories where such a move met an order still owed, 10 ended so. No track is lost.

**A smaller cost beside it, for six hours only.** After a sync that stopped at the job queue with a removal still to send, or one that skipped a side while a track the service had withdrawn was gone and is now listed again, a move that should lead does not, since the list still holds what the last sync's kept order lacks or was to take off. Both end as they did before R-3110.

**Closes when:** the pair is held, or the gate says that the order may be an old list, where such a move stands as an order Tidal is known to have had, as a stopped order's is held (R-3041), driven through `sync pair`; or a kept order says whether an old list could still be served when it was read. `test_one_put_back_where_tidal_is_known_to_have_had_it_leads_over_no_order_still_owed` pins today's end, and `test_the_true_list_after_a_skipped_sync_that_read_an_old_one_is_no_move` what must stay. An issue: an order a person made on Tidal is undone and the pair said synced.
