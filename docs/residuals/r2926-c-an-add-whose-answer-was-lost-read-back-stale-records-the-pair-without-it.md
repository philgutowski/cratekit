---
title: An account add whose answer was lost and whose read back is served stale records the pair as synced without the added track
found: while building R-2926, #1749, 2026-12-22.
issue: no
---

**The mechanism.** `add_tracks` reads the playlist again when the provider's
answer leaves out an asked track, as a retried add does whose first answer was
lost (U270). When that read is served from before the add, the track reads as
refused. With no order to send, `_write_account` takes the same reading as the
playlist after the write, and the pair's snapshot is recorded from it.

**Measured cost.** Driven through the verb on the stand in: two tracks held, one
added and landed, the answer empty and the read back stale. The run said 0 added
on the account and recorded the two old tracks as the account's side, so taking
that track off on Tidal before the next sync would read as one to put back. The
next right read plans no wrong write by itself, since both sides hold the track.
A lost answer and a stale read are each measured live; the two together are not.
Beside `r2926-a`, the readers that do not ask at all.

**Closes when:** the read back after an unconfirmed add is held to the declared
count, by `listing.read_is_stale`, and a stale one leaves the pair pending. Ledger
only: both faults must fall on the same request.
