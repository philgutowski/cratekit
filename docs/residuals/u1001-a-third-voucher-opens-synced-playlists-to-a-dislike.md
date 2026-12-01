---
title: A dislike's reservation in the outbound ledger vouches for taking tracks off a playlist the product did not make
found: at the build of #1165, U1001, 2026-12-01.
issue: no
---

**The mechanism.** The client's `remove_tracks` refused every playlist that
is neither product made nor half of a pair (R-836, U130). Nearly every
playlist the library syncs is one of Phillip's own, so U1001 could not take
a disliked version off one through the existing write. Decision 4 on #1148
asks for exactly that removal, so U1001 added a third voucher, taken as the
conservative way to honour it. It applies to `remove_tracks` alone, never
`order_tracks`, and only for the very tracks a removal in the ledger's
`dislikes` map holds reserved on that playlist. `swipe unlist` writes the
reservation just before the call and releases it after, in a `finally`. A
pass releases any reservation a killed run left before it plans, and a
settlement clears its own (`modules/outbound/ledger_dislikes.py`,
`TidalAccount._vouched`).

**Measured cost.** None measured. The review drove a killed run, then the
real client removing an unreserved track while the reservation stood. The
fix round closed that: the voucher now names its tracks, and stale
reservations are released. The four other callers of `remove_tracks` were
read, not driven, toward a reserved playlist.

**Closes when:** Phillip confirms the widening at the first live run (the
attended card this unit files), or asks for a narrower route. Ledger only.
