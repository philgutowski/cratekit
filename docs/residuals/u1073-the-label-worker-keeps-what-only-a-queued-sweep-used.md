---
title: The label worker still shares its reads across a job's items and reads a run id from the payload, which only a queued sweep needed
found: at the review of #1367, U1073, 2026-12-23.
issue: no
---

**The mechanism.** The one job the label worker in `src/cratekit/label/cli.py`
now serves is `label.import`, always one item and no run id in its payload. The
per job caches it keeps across items, and the payload's half of the run id it
passes on, were for a sweep of every label. The worker's tests still queue
several labels under the import's key, a shape no verb queues.
R-884, on the same resume, closed when U1073 removed the retired verb.

**Measured cost.** None to a person. The card kept the worker as it stands.

**Closes when:** the worker is cut to one item, with its tests, or a verb
queues several labels again. Ledger only.
