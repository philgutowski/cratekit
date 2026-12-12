---
title: A native landing still finds the label catalogue tree by its declared name, so after a rename it makes a second Record Labels beside it
found: at the build of #1520, U1118, 2026-12-12.
issue: no
---

**The mechanism.** `label_filing._resolve` finds the catalogue tree's folder at the playlist root by the taxonomy's display (`Record Labels`). U1118 records the folder a landing files under as the tree's root in the registry, and pair discovery leaves out every recorded root, but the landing itself never reads that root: once a person renames the tree (`LABELS`), the next native landing with label tracks makes a new `Record Labels` folder and files there, so the label folders split across two trees.

**Measured cost.** Not driven against a live library. On the fixtures both trees are left out of `crate sync pair`, so nothing reaches the account; the cost is a second folder in rekordbox the person has to merge by hand. Left by the brief, which asked only for discovery.

**Closes when:** the landing resolves the catalogue tree by a recorded root that is still live before its display, or the person's taxonomy names the tree as rekordbox does.
