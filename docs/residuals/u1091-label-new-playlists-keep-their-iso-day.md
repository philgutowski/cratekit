---
title: A label's new releases playlist still ends in its ISO day, 2026 new 2026-10-03
found: at the review of #1430, U1091, 2026-12-09.
issue: no
---

**The mechanism.** `label/dated.py` names a label's dated playlist
`<Label> <year> new <YYYY-MM-DD>`, a date appended to a playlist name, which
Phillip's words for U1091 cover. The brief named only the INBOX and set names,
and `label dated` ages these playlists by the day in the name
(`labels.new_playlist_age_days`), which a month word cannot give.

**Measured cost.** None from the change: the label playlists keep the form
they had. Taken conservatively, unchanged, since a month word would cost the
age check its day.

**Closes when:** Phillip says whether label playlists take the month word too,
which needs the age read from somewhere other than the name. Ledger only.
