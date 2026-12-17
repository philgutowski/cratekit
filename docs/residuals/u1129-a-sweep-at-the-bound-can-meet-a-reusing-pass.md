---
title: A sweep at the 24 hour bound can remove a kept mix a pass in another process has just judged reusable
found: at the review of #1553, U1129, 2026-12-17. Argued from the source, not driven.
issue: no
---

**The mechanism.** `fetch.fetched` judges a kept recording with `_reusable`
and then unlinks its record, so no sweep reads it as waiting. Between the two
there is a window. A pass over another address in another process, sweeping
at that same moment with the download just past `fetch.KEPT_HOURS`, removes
the folder, and the reusing pass meets a missing file in the carver or the
identifier, a refusal over a recording that is gone.

**Measured cost.** Unmeasured: it needs two passes in two processes within
the same instant, at the 24 hour boundary. The reusing pass refuses loudly
and nothing in the library is touched; a rerun fetches again.

**Closes when:** the record is claimed by an atomic rename before it is
judged, so a sweep and a reuse cannot both hold it. Ledger only.
