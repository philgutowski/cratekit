---
title: A set landing's rehearsal walks the live music folder twice, once for each plan
found: at the review of #1528, R-2689, 2026-12-12.
issue: no
---

**The mechanism.** Since R-2689 the rehearsal area's set plan builds its
library view on the live library (`set_playlist._LibraryView`, through
`match_cli.library_view`), as the rehearsal's own live plan already does, so a
set landing's rehearsal indexes the whole live music folder twice where it
indexed it once and the area's near empty folder once before.

**Measured cost.** On 3000 synthetic files a walk took 0.38 to 0.41 seconds
over three runs with a warm cache, about 0.13 ms a file; the cost on Phillip's
library and disk was not measured. Only a landing with `--set` pays it, and
only when rehearsed.

**Closes when:** the two plans share one library view, built once per
rehearsal, or a timing on the real library shows the second walk is cheap.
Ledger only.
