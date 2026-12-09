---
title: setbuild --from-sets fails all of MixesDB as a layout change when its search passes 200 hits, and asks for a retry that cannot help
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** `mixesdb.searched` reads at most four result pages of 50 and raises `LayoutChanged` past them, so the whole source is a `layout` failure; with set79 holding no set the verb refuses `setbuild-sources-unread` with a retry later remedy, which the same hit count never cures, and with set79 holding sets every MixesDB set is dropped behind a warning. A search whose every hit is a page with no Tracklist section fails the same way, as it did before the bound.

**Measured cost.** Driven at the review with fixture answers through the verb. Whether a live anchor's full text search passes 200 hits is unmeasured, since no live page is fetched in the cloud.

**Closes when:** the reader keeps the sets it read up to the bound and the report names what was cut, with its own failure word rather than `layout`.
