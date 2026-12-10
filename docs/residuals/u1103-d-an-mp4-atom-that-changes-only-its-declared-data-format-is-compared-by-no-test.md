---
title: The no op comparison's MP4 data format and an equal write's ID3v2.3 version are held by no test
found: at the review of #1464, U1103, 2026-12-10.
issue: no
---

**The mechanism.** `core.tags._stored` compares an MP4 freeform atom by its bytes and its declared data format; dropping the format from the comparison kills no test, since no writer changes the format alone. And an equal write no longer saves, so an ID3v2.3 MP3 is no longer upgraded to v2.4 by a write that changes nothing.

**Measured cost.** None found: the review read every tag write caller under `src` and found none that relies on a save to upgrade the version, and no writer sets a format the atom did not have.

**Closes when:** a test pins the format half of the comparison, or the half is removed as unreachable. Ledger only.
