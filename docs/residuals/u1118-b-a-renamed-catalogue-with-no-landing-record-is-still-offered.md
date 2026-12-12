---
title: A label folder of a renamed catalogue tree is still offered to the account when neither a landing record nor the followed labels name it
found: at the build of #1520, U1118, 2026-12-12.
issue: no
---

**The mechanism.** For a tree renamed before any root was recorded, discovery finds the catalogue only through `label_filing.filed_folders`: a year playlist a native landing's record names, still under its label folder under a top folder at the playlist root that no keep folder names. Under that top, a folder is cut only when its name is a label those records name or a followed label; a label folder named for neither (a label since unfollowed, one built by hand), a tree no native landing filed into, and a session log that cannot be listed are offered again as new account playlists. The derived folders are read on every run and never written to the registry, since a folder written once would stick on one a person later reshapes. A followed label's name on a folder of the author's own under the same top would be cut. `crate label playlists` reads only the account, so the brief's second recording seam was taken as the landing records' read.

**Measured cost.** Driven on the fixtures (`tests/test_sync_pair_catalog.py`): an unfollowed label folder under a renamed tree is planned as `create`, on the gate where it can be skipped. Whether Phillip's `LABELS` is found whole is read at the next attended pass.

**Closes when:** the next pass lists every LABELS playlist under `not paired` with `pair_skip_folders` at its default, or a verb records a named root by hand.
