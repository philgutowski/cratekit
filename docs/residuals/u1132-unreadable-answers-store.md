---
title: With the answers store unreadable, sync pair knows Sift's playlists only by their names, and its check reads the store again
found: at the review of #1556, U1132, 2026-12-17.
issue: no
---

**The mechanism.** `pair_discover.sift_marks` reads the rows `crate swipe apply` recorded for Liked and Disliked through a connection that cannot write. When the store file exists and cannot be read (a schema this build does not read, a file that is not a database, a missing table), it falls back to every live playlist named as a role (`swipe.marks.NAMES`): a Sift playlist renamed in rekordbox is then offered to the account, and a person's own playlist named Liked or Disliked is listed, or, already paired, named under `left out`, until the store reads again. The pair check before the write reads the store again rather than the plan's reading, so a store readable at the plan and unreadable at the answer would read a planned playlist of a person's own named Disliked as moved, and stop the run `decision-stale`.

**Measured cost.** Driven by the review on a copy with the store's schema set to 0 and with a file that is not a database: `Playlists Nope` (a renamed recorded Disliked) was made on the account, and a person's own paired Liked was named under `left out`. No producer of an unreadable store in ordinary use was found: two candidates were driven (a writer holding the store's lock, which a read through WAL passes at once, and a schema change, which has never moved off 1), and neither produces it. The conservative reading of the card (leave out only Sift's playlists by their role) was kept, so the fallback guesses by name rather than holding every new playlist.

**Closes when:** a producer of an unreadable store is found and the fallback is chosen for it, by name, every new playlist held, or the plan refused; and the check reuses the plan's reading. Ledger only: no producer reached.
