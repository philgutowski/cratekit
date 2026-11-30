---
title: Two libraries whose first backups to one empty destination list it before either writes its marker both claim it, and both are refused from then on
found: at the review of #1107, U977, round one, 2026-11-30.
issue: no
---

**The mechanism.** The plan lists a destination, and the run writes the
marker as its first act. Two libraries planning against the same empty folder
inside that window both find it empty and both write their markers; the
folder then carries two identities and both libraries are refused
`backup-destination-foreign`, which names both. Round one's fix moved the
marker ahead of the transfer, so the window is the time between the listing
and the marker, not the length of the sync.

**Measured cost.** Driven at round one by interleaving two plans and two runs
in one process, before the fix narrowed it; no two machines were driven. No
data is lost: both are refused before either sends again.

**Closes when:** two libraries are seen claiming one folder at once, then a
claim that reads the folder back after writing. Ledger only.
