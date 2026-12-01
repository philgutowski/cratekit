---
title: A label go's landing is never rehearsed, so an app answer to it is always refused none
found: at the review of #1083, U964, 2026-12-01.
issue: no
---

**The mechanism.** `label sync --go` runs the shared tail and then `tail.land` alone (`cli/label_sync.py`); only `sync land` and `sync bandcamp` call `tail.rehearse`. Its landing's gate therefore reads `rehearsal_verdict` `none`, and an answer recorded as `app` on it is refused `rehearsal-verdict-refused`. The card's brief said `label sync --go` rehearses inside the verb; it does not, and did not before this card.

**Measured cost.** Not driven: read from the source. A session answering as `session` is unchanged; only the menu bar app cannot land a label go, and no app card drives one yet.

**Closes when:** `label sync --go` rehearses through `tail.rehearse` with its landing's arguments, as `sync land` does, or the app cards say a label go is a terminal's.
