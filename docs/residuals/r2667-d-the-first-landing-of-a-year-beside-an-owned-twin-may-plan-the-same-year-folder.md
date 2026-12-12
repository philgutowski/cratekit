---
title: The first landing of a year beside an owned twin may plan the same year folder
found: at the review of #1514, R-2667, 2026-12-12.
issue: no
---

**The mechanism.** At the landing's gate the owned step plans the twin beside it. Where `Custom Playlists <year>` does not exist yet, both the landing and the twin may plan to make it, and the folder's id is part of the twin's identity (`sync/twins.py`). If the twin is approved first, the landing's plan may then write other than its rehearsal did, and the app applies a landing only over an equal rehearsal or one differing in paths.

**Measured cost.** Not driven: read from the source only, so neither reachability nor cost is measured.

**Closes when:** a test drives a pass at its first landing of a year with an owned twin approved first, and the landing is approved after it.
