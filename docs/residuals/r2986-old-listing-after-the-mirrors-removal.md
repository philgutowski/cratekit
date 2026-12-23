---
title: A whole listing from before the mirror took a track off reads that track as a person's add, and files it back
found: at round two of the review of R-2986, #1803, 2026-12-23.
---

**The mechanism.** The mirror's removal leaves the track out of the snapshot. A later
listing from before that removal, as long as its count, is not told stale by
`listing.read_is_stale`, so the track it still shows is on the account and in no
snapshot. The pairs hold a listing to what their last write left (R-2942); the mirror
does not.

**Measured cost.** Driven by the reviewer on the stand in with the old listing
simulated: the next organize plans "put in on the account" and files the row back. A
confirmed add the mirror removed does the same on `main` before this. The provider
serving such a list after a mirror removal was not driven.

**Closes when:** a removal by the mirror is remembered with its time, and a track
listed again with an added time before it is not read as an edit. Ledger only.
