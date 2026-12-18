---
title: A set job with no frozen name is looked up by its page's cleaned name, so a playlist made from a symbol title before U1128 is not found by it
found: at the review of the branch for #1552, U1128, 2026-12-17.
issue: no
---

**The mechanism.** U1128 cleans a page's title and uploader before they name a set (`set_common.plain_words`, called by `set_playlist.words_from_page`). A job carries a frozen name since U129, and the frozen name wins everywhere. A job queued before that freeze, or one whose set could not be named when it was queued, has none, so `names_for_job`, `set_playlist.name_found` and the redate readers recompute its name from the page. For a page whose title or uploader holds a pictograph, emoji or box drawing character, that name now differs from the one a playlist made before U1128 carries. `playlist_names` keeps the form made before U1091 as a second spelling; nothing keeps the form made before U1128.

**Measured cost.** Not driven: no job queued before this unit was read. A miss would show as a backfill planning a playlist already made, or a rename or redate not finding one, each at its own gate.

**Closes when:** a reader that recomputes a set's name tries the uncleaned spelling after the cleaned one, as `playlist_names` tries the form made before U1091, or a read of a real job store shows no unfrozen set job whose page carries a symbol. Ledger only: it needs a job older than U129 and a symbol in its page.
