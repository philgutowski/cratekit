---
title: Five of swipe unlist's held read guards are held by no verb level test
found: at the review of #1281, U1037, 2026-12-01.
issue: no
---

**The mechanism.** Round one changed each of these and the three touched test
files stayed green: `SyncedReads.tracks` without its `timedelta(0) <=` bound
on a read stamped in the future; `swipe unlist` reading in the synced order
rather than `engine.ordered`'s (the order is tested on the function alone);
the `read` figure counting a playlist the account no longer lists; `_tracks`
accepting a stored track of more than three fields; and
`removed.whole_listing` dropping a row the reader set aside (U213) from
`tracks`, so a disliked version on such a row would go unmatched and settle.
The last is shared code now; whether `main`'s copy inside `unlist.read` was
held was not measured.

**Measured cost.** Driven as mutations only; each passes the suite. No input
was driven that makes the shipped code take any of these paths wrongly.

**Closes when:** a verb level test reads the waiting version's playlist before
a ceiling stop, one matches a disliked track on a set aside row from a fresh
and a held read, and one each pins the future bound, the `read` figure and the
three field shape. Ledger only: a test gap, no shipped defect.
