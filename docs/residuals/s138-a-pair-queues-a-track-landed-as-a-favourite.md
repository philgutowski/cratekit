---
title: A sync pair queues for download a track that landed the same day as a favourite alone
found: at sitting 138, 2026-12-28, reading the pair gate after the night's landing.
issue: no
---

**The mechanism.** A row a landing adds carries no ISRC in the database until rekordbox has read its file, so a pair knows it by the landing's own record. `landed_anywhere` in `src/cratekit/sync/pair_read.py` reads the rows of the INBOX playlists landings made, and a track that came in from the hearts alone is in no INBOX playlist. The pair then finds no row for it, and its plan lists the track as one to acquire.

**Measured cost.** Three tracks landed from the hearts at 15:44Z (MARXO, BILLIE HOUSE; Elliot Thorne, Erosion; Dominique Fils-Aimé, Feeling Good) and the pair planned a minute later queued all three with three the library did lack, in job `2026-12-28T15:52:19Z-7fba1713a548655d`. No file was downloaded twice: the next pass took the job, counted the three as owned and downloaded the other three. The three reached the paired playlist one pair sync late, and the first plan's gate read as if owned tracks would be fetched again.

**Closes when:** a pair planned after a landing finds a row that landed from the hearts alone, by the ISRC in its file, and adds it to the twin in that sync, a test holding it. Ledger only, since nothing is downloaded twice and the next sync puts it right.
