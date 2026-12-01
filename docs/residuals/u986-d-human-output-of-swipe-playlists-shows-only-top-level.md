---
title: The human output of crate swipe playlists shows only the top level nodes
found: at the review of #1150, U986, 2026-12-01.
issue: no
---

**The mechanism.** `swipe playlists` answers a nested tree on the review set surface, and the default renderer prints only the top level items, so a person reading it cannot find a playlist inside a folder or its id.

**Measured cost.** Read by the reviewer; the card asks for JSON, which carries the whole tree.

**Closes when:** the renderer walks `children`, or the verb gains a flat human view. Ledger only.
