---
title: One saved page that cannot be read or holds no tracklist leaves every saved page unread
found: at the review of #1596, U1147, 2026-12-18.
issue: no
---

**The mechanism.** `tracklists1001.read_saved` reads the files in turn and raises on the first that cannot be read or parsed, so the whole 1001tracklists source is one failure.

**Measured cost.** Driven by the review with a stub in a folder of three: every saved set is missing from the report, and the source is named unread with the failing file, never a clean report.

**Closes when:** each file is read on its own, the good ones kept and each bad one named beside them. Ledger only: the report says what was not read.
