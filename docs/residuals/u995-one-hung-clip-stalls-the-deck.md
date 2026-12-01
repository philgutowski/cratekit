---
title: One clip that never answers stalls the phone's deck, since a load has no timeout and tracks join in deal order
found: at the review of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** `queue.js` loads a deal's clips together but adds the
tracks in deal order, awaiting each in turn, and `api.js` gives a fetch no
timeout. A clip request that hangs holds every track behind it, and no
refill starts while that deal is still filling.

**Measured cost.** Driven by the review against the fake: with clip 1 never
answering, the deck still showed loading after four seconds though five
other clips had arrived. Whether a phone on Tailscale meets a request that
hangs rather than fails is unmeasured.

**Closes when:** a media fetch has a timeout and a track joins the deck as
its own load settles. Ledger only.
