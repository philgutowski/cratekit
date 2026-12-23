---
title: An add whose read back listed the playlist and then failed asking whether it is stale calls a track it showed not known
found: round one's review of R-2982, #1802, 2026-12-23.
issue: no
---

**The mechanism.** `_added_read_back` lists the playlist and, where it is short of its count,
asks past its end. When that question raises, `add_tracks` leaves every asked track no
answer named unconfirmed, one the listing did show included.

**Measured cost.** Driven through the adapter on fakes: a hidden track keeps the listing under
its count, a track lands unnamed and is listed, and the question loses its connection. The
track is unconfirmed, so it is never recorded as the product's own, which is R-2981's cost.
Nothing is lost or added twice.

**Closes when:** a track the listing showed counts as landed there too. Ledger only: it needs
an unnamed track, a withheld one and a failure on the last request together.
