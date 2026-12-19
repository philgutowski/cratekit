---
title: The tombstone intake unland writes may keep the track that was wanted from landing again
found: at the review of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** The card asks that each row taken out is tombstoned so no sync lands it again, so the verb uses `finish_removed`, which tombstones the row's version by its artist and title. Acquisition suppresses any wanted track under that identity. A false match is a wrong file landed for a wanted track: if its row carries the wanted track's artist and title, the tombstone would keep the right file from ever landing.

**Measured cost.** Unmeasured: no landing whose falsely matched row carries the wanted track's name was driven. The attended live run on a throwaway landed track is where it can be read.

**Closes when:** Phillip's sitting confirms, from a real false match, whether the row carries the file's own tags or the wanted track's; if the wanted track's, the verb records its removal without a tombstone. Ledger only until measured.
