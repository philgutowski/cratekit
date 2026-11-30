---
title: When the vox My Tag cannot be read, analyze check's default output does not say so
found: at the review of #1099, U971, 2026-11-30.
issue: no
---

**The mechanism.** `rekordbox_check.vox_marked` answers a read the library
refuses, or a My Tag row the binding cannot load, as the tag not read: every
row's `vox_tag` is null and the summary carries `vox_tag_unread` with the
reason. Only the json output carries either; the default output's
`check.rekordbox_vocal` line counts the vocal readings and says nothing of the
tag.

**Measured cost.** None to the verdict or the exit status, which the reading
never moves (driven, round one and two). A person reading the default output
is not told the tag column of the json is unknown rather than false.

**Closes when:** the line, or a warning, names the tag not read; the card that
makes the check's vocal output something a person decides on (U972 or U973)
is the place. Ledger only: a wording finding.
