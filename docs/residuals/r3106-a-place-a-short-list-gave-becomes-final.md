---
title: Where Tidal serves a list without a track it gives no title, the sync writes its row past others with nothing named, and that place is later kept as a person's
found: at the review of R-3106's merge, #1921, 2026-12-28.
issue: no
---

**The mechanism.** A track the short list does not show, with no place left beside the others in Tidal's order, goes behind the row before it in rekordbox. `main` does so too. Nothing says that place was ours, so the next sync reads it as rekordbox's own.

**Measured cost.** Driven on fakes, no stop and no skipped sync. 1, 2, 3, 4 synced; 2 has no title; rekordbox put to 4, 2, 1, 3 and synced. Tidal put to 1, 2, 3, 4 and served without 2: `main` and this unit both write 1, 3, 4, 2 to rekordbox, unnamed. Tidal then listed whole and put to 1, 2, 4, 3, both sides end 1, 4, 2, 3 on `main` and 1, 4, 3, 2 with R-3106, though a person's rekordbox order and Tidal both had 2 ahead of 3. SO R-3106 MAKES THIS ONE WORSE: it holds 2 to its side of every row, one of which our own write gave it, where `main` puts it behind the nearest, which moved. Of 130 random histories of this shape, two tracks the person's rekordbox order and Tidal both had one way ended the other, unnamed, in 2 with R-3106 alone, 13 on `main` alone and 10 on both. No track is lost.

**Closes when:** a sync off a short list records a place it gave a track the list does not show, and the next does not read it as a person's. Ledger only, by the board bar: it needs a track with no title and a list served short, and no track is lost.
