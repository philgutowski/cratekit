---
title: setbuild --from-sets drops a set79 set it read but could not place the anchor in, without a word
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** set79's track page lists every set that played the anchor, so each of those sets played it. `pairings.found_in` keeps only a set whose tracklist names the anchor by `is_anchor`; a set crediting it differently ("R. Vale"), or whose tracklist block holds no rows, is dropped and set79 still reads as answered. A search link that does not read as `Artist - Title` gives no track page, and `setbuild-no-sets` then says neither source lists a set.

**Measured cost.** Driven at the review on the fixture pages: each case drops the set with set79's failure empty, and the third refuses with a message that is false for that page. The live layout is assumed by design (U1087's record), so whether a live page produces it is unmeasured.

**Closes when:** a set a track page lists and the reader cannot place the anchor in is named in the report, and the attended run that records the live pages settles the search link's shape.
